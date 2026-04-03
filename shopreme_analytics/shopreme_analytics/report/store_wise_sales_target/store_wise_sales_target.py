# Copyright (c) 2026, Shopreme,inc and contributors
# For license information, please see license.txt

# import frappe


import frappe
from frappe import _
from frappe.utils import getdate, flt
from dateutil.relativedelta import relativedelta
from datetime import timedelta

def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    
    total_row = get_total_row(data)
    report_summary = get_report_summary(total_row)
    
    if total_row:
        data.append(total_row)

    chart = get_chart(data)
    
    report_message = """
        <div style="padding: 10px; background-color: var(--bg-light-gray); border-radius: 8px; margin-bottom: 15px; font-size: 13px;">
            <b>Report Calculations:</b><br>
            <ul style="margin-bottom: 0; padding-left: 20px;">
                <li><b>Groups:</b> Automatically roll up Targets and Sales from child stores across all levels.</li>
                <li><b>Period Target:</b> Base monthly target scaled to fit the selected date range.</li>
                <li><b>Gross Sales:</b> Total of all POS sales (excluding returns).</li>
                <li><b>Returns:</b> Total of all POS returns (Credit Notes).</li>
                <li><b>Net Sales:</b> Gross Sales - Returns.</li>
            </ul>
        </div>
    """

    return columns, data, report_message, chart, report_summary

def get_report_summary(total_row):
    if not total_row:
        return []

    variance = flt(total_row.get("variance", 0))
    achieved = flt(total_row.get("achieved_percentage", 0))

    return [
        {
            "value": total_row.get("target", 0),
            "indicator": "Blue",
            "label": _("Global Target"),
            "datatype": "Currency",
        },
        {
            "value": total_row.get("net_sales", 0),
            "indicator": "Blue",
            "label": _("Global Net Sales"),
            "datatype": "Currency",
        },
        {
            "value": variance,
            "indicator": "Green" if variance >= 0 else "Red",
            "label": _("Net Variance"),
            "datatype": "Currency",
        },
        {
            "value": achieved,
            "indicator": "Green" if achieved >= 100 else "Red",
            "label": _("Total % Achieved"),
            "datatype": "Percent",
        }
    ]

def get_columns():
    return [
        {
            "fieldname": "warehouse",
            "label": _("Store (Warehouse)"),
            "fieldtype": "Data", # Required for Tree indenting to work
            "width": 240
        },
        {
            "fieldname": "target",
            "label": _("Period Target"), 
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "gross_sales",
            "label": _("Gross Sales"),
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "returns",
            "label": _("Returns"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "net_sales",
            "label": _("Net Sales"),
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "variance",
            "label": _("Variance"),
            "fieldtype": "Currency",
            "width": 120
        },
        {
            "fieldname": "achieved_percentage",
            "label": _("% Achieved"),
            "fieldtype": "Percent",
            "width": 110
        }
    ]

def get_data(filters):
    from_date = getdate(filters.get("from_date"))
    to_date = getdate(filters.get("to_date"))
    
    delta = relativedelta(to_date + timedelta(days=1), from_date)
    months_multiplier = delta.years * 12 + delta.months + (delta.days / 30.0)

    # 1. Fetch ALL secure warehouses in the exact Tree order (lft)
    warehouses = frappe.get_all(
        "Warehouse",
        filters={"company": filters.get("company")},
        fields=[
            "name as warehouse", "parent_warehouse", "is_group", 
            "custom_shopreme_retail_store", "custom_shopreme_store_target"
        ],
        order_by="lft asc"
    )

    if not warehouses:
        return []

    warehouse_names = [w.warehouse for w in warehouses]

    # 2. Fetch POS Data only for the allowed warehouses
    pos_data = frappe.db.sql("""
        SELECT
            item.warehouse,
            IFNULL(SUM(CASE WHEN item.base_net_amount > 0 THEN item.base_net_amount ELSE 0 END), 0) AS gross_sales,
            ABS(IFNULL(SUM(CASE WHEN item.base_net_amount < 0 THEN item.base_net_amount ELSE 0 END), 0)) AS returns,
            IFNULL(SUM(item.base_net_amount), 0) AS net_sales
        FROM `tabPOS Invoice Item` item
        JOIN `tabPOS Invoice` inv ON inv.name = item.parent
        WHERE inv.docstatus = 1
          AND inv.posting_date BETWEEN %(from_date)s AND %(to_date)s
          AND item.warehouse IN %(wh_list)s
        GROUP BY item.warehouse
    """, {
        "from_date": from_date, 
        "to_date": to_date, 
        "wh_list": tuple(warehouse_names)
    }, as_dict=True)

    pos_map = {row.warehouse: row for row in pos_data}

    # 3. Initialize the Data Map
    wh_map = {}
    for w in warehouses:
        base_target = flt(w.custom_shopreme_store_target)
        
        wh_map[w.warehouse] = {
            "warehouse": w.warehouse,
            "parent_warehouse": w.parent_warehouse,
            "is_group": w.is_group,
            "is_retail": w.custom_shopreme_retail_store,
            # Groups start at 0 and roll up. Physical stores calculate their dynamic target.
            "target": base_target * months_multiplier if not w.is_group else 0.0, 
            "gross_sales": flt(pos_map.get(w.warehouse, {}).get("gross_sales", 0.0)),
            "returns": flt(pos_map.get(w.warehouse, {}).get("returns", 0.0)),
            "net_sales": flt(pos_map.get(w.warehouse, {}).get("net_sales", 0.0)),
            "indent": 0,
            "has_retail_child": False # Used to hide irrelevant branches (e.g., Raw Materials)
        }

    # 4. Roll up Data (Bottom-Up Traversal)
    for w in reversed(warehouses):
        current = wh_map[w.warehouse]
        parent_name = current["parent_warehouse"]
        
        if parent_name and parent_name in wh_map:
            parent = wh_map[parent_name]
            
            # Roll up the financial totals infinitely up the tree
            parent["target"] += current["target"]
            parent["gross_sales"] += current["gross_sales"]
            parent["returns"] += current["returns"]
            parent["net_sales"] += current["net_sales"]
            
            # If a child is a retail store, flag the parent to ensure it stays visible
            if current["is_retail"] or current["has_retail_child"]:
                parent["has_retail_child"] = True

    # 5. Build Final List, Calculate Math, and Set Indents (Top-Down Traversal)
    final_data = []
    indent_map = {}

    for w in warehouses:
        row = wh_map[w.warehouse]
        
        # Filter: Only show Retail Stores, or Parent Groups that contain Retail Stores
        if not row["is_retail"] and not row["has_retail_child"]:
            continue

        # Calculate exact Indent level for perfect UI nesting
        if not row["parent_warehouse"] or row["parent_warehouse"] not in indent_map:
            row["indent"] = 0
        else:
            row["indent"] = indent_map[row["parent_warehouse"]] + 1
        indent_map[row["warehouse"]] = row["indent"]

        # Calculate final Variance & Percentage using the rolled-up numbers
        row["variance"] = row["net_sales"] - row["target"]
        if row["target"] > 0:
            row["achieved_percentage"] = (row["net_sales"] / row["target"]) * 100
        else:
            row["achieved_percentage"] = 100 if row["net_sales"] > 0 else 0

        final_data.append(row)

    return final_data

def get_total_row(data):
    if not data:
        return None

    total = {
        "warehouse": "Total", 
        "target": 0.0,
        "gross_sales": 0.0,
        "returns": 0.0,
        "net_sales": 0.0,
        "variance": 0.0,
        "achieved_percentage": 0.0,
    }

    for row in data:
        # Crucial: Only sum physical stores (is_group == 0) to avoid double counting the rolled-up groups!
        if row.get("is_group") == 0 and row.get("warehouse") != "Total":
            total["target"] += flt(row.get("target"))
            total["gross_sales"] += flt(row.get("gross_sales"))
            total["returns"] += flt(row.get("returns"))
            total["net_sales"] += flt(row.get("net_sales"))
            total["variance"] += flt(row.get("variance"))

    if total["target"] > 0:
        total["achieved_percentage"] = (total["net_sales"] / total["target"]) * 100
    else:
        total["achieved_percentage"] = 100 if total["net_sales"] > 0 else 0

    return total

def get_chart(data):
    chart_data = [row for row in data if not row.get("is_group") and row.get("warehouse") != "Total"]

    if not chart_data:
        return None

    # FIX: Use .get() instead of dot notation since these are standard Python dicts now
    labels = [row.get("warehouse") for row in chart_data]
    targets = [row.get("target") for row in chart_data]
    actuals = [row.get("net_sales") for row in chart_data]

    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Period Target"), "values": targets},
                {"name": _("Net Sales"), "values": actuals}
            ]
        },
        "type": "bar",
        "colors": ["#fc4f51", "#78d6ff"]
    }