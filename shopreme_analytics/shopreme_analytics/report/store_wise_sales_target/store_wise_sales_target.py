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
    
    # 1. Generate the Scorecard Summary BEFORE appending the total_row to the data grid
    report_summary = get_report_summary(total_row)
    
    if total_row:
        data.append(total_row)

    chart = get_chart(data)
    
    report_message = """
        <div style="padding: 10px; background-color: var(--bg-light-gray); border-radius: 8px; margin-bottom: 15px; font-size: 13px;">
            <b>Report Calculations:</b><br>
            <ul style="margin-bottom: 0; padding-left: 20px;">
                <li><b>Period Target:</b> Base monthly target scaled to fit the selected date range.</li>
                <li><b>Gross Sales:</b> Total of all POS sales (excluding returns).</li>
                <li><b>Returns:</b> Total of all POS returns (Credit Notes).</li>
                <li><b>Net Sales:</b> Gross Sales - Returns.</li>
                <li><b>Variance:</b> Net Sales - Period Target.</li>
            </ul>
        </div>
    """

    # 2. Return the report_summary as the 5th element in the tuple
    return columns, data, report_message, chart, report_summary

def get_report_summary(total_row):
    if not total_row:
        return []

    variance = flt(total_row.get("variance", 0))
    achieved = flt(total_row.get("achieved_percentage", 0))

    # This array builds the visual scorecards. 
    # Green indicator if they beat the target, Red if they missed it.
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
            "fieldtype": "Link",
            "options": "Warehouse",
            "width": 180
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

    # Fetch only the warehouses this specific user is allowed to see
    allowed_warehouses = frappe.get_all(
        "Warehouse",
        filters={"custom_shopreme_retail_store": 1, "company": filters.get("company")},
        pluck="name"
    )

    if not allowed_warehouses:
        return []

    filters["allowed_warehouses"] = tuple(allowed_warehouses)

    query = """
        SELECT
            w.name AS warehouse,
            IFNULL(w.custom_shopreme_store_target, 0) AS base_monthly_target,
            IFNULL(SUM(CASE WHEN pii.base_net_amount > 0 THEN pii.base_net_amount ELSE 0 END), 0) AS gross_sales,
            ABS(IFNULL(SUM(CASE WHEN pii.base_net_amount < 0 THEN pii.base_net_amount ELSE 0 END), 0)) AS returns,
            IFNULL(SUM(pii.base_net_amount), 0) AS net_sales
        FROM
            `tabWarehouse` w
        LEFT JOIN (
            SELECT item.warehouse, item.base_net_amount
            FROM `tabPOS Invoice Item` item
            JOIN `tabPOS Invoice` inv ON inv.name = item.parent
            WHERE inv.docstatus = 1
            AND inv.posting_date BETWEEN %(from_date)s AND %(to_date)s
        ) pii ON pii.warehouse = w.name
        WHERE
            w.name IN %(allowed_warehouses)s
            AND w.company = %(company)s
        GROUP BY
            w.name, w.custom_shopreme_store_target
    """

    raw_data = frappe.db.sql(query, filters, as_dict=True)

    for row in raw_data:
        row["target"] = row["base_monthly_target"] * months_multiplier
        row["variance"] = row["net_sales"] - row["target"] 
        
        if row["target"] > 0:
            row["achieved_percentage"] = (row["net_sales"] / row["target"]) * 100
        else:
            row["achieved_percentage"] = 100 if row["net_sales"] > 0 else 0

    return raw_data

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
    chart_data = [row for row in data if row.get("warehouse") != "Total"]

    if not chart_data:
        return None

    labels = [row.warehouse for row in chart_data]
    targets = [row.target for row in chart_data]
    actuals = [row.net_sales for row in chart_data]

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