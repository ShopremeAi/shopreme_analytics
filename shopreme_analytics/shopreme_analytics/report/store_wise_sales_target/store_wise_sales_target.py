# Copyright (c) 2026, Shopreme,inc and contributors
# For license information, please see license.txt

# import frappe


import frappe
from frappe import _

def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    chart = get_chart(data)

    return columns, data, None, chart

def get_columns():
    return [
        {
            "fieldname": "warehouse",
            "label": _("Store (Warehouse)"),
            "fieldtype": "Link",
            "options": "Warehouse",
            "width": 200
        },
        {
            "fieldname": "target",
            "label": _("Monthly Target"),
            "fieldtype": "Currency",
            "width": 150
        },
        {
            "fieldname": "actual_sales",
            "label": _("Actual Sales"),
            "fieldtype": "Currency",
            "width": 150
        },
        {
            "fieldname": "variance",
            "label": _("Variance"),
            "fieldtype": "Currency",
            "width": 150
        },
        {
            "fieldname": "achieved_percentage",
            "label": _("% Achieved"),
            "fieldtype": "Percent",
            "width": 120
        }
    ]

def get_data(filters):
    # We use base_net_amount to ensure we are calculating pure sales revenue 
    # without taxes, and standardized to the company's base currency.
    query = """
        SELECT
            w.name AS warehouse,
            IFNULL(w.custom_shopreme_store_target, 0) AS target,
            (
                SELECT IFNULL(SUM(sii.base_net_amount), 0)
                FROM `tabSales Invoice Item` sii
                JOIN `tabSales Invoice` si ON si.name = sii.parent
                WHERE sii.warehouse = w.name
                AND si.docstatus = 1
                AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
            ) AS actual_sales
        FROM
            `tabWarehouse` w
        WHERE
            w.custom_shopreme_retail_store = 1
            AND w.company = %(company)s
    """

    raw_data = frappe.db.sql(query, filters, as_dict=True)

    for row in raw_data:
        # Calculate variance (Positive means they beat the target)
        row["variance"] = row["actual_sales"] - row["target"] 
        
        # Calculate Percentage
        if row["target"] > 0:
            row["achieved_percentage"] = (row["actual_sales"] / row["target"]) * 100
        else:
            row["achieved_percentage"] = 100 if row["actual_sales"] > 0 else 0

    return raw_data

def get_chart(data):
    if not data:
        return None

    labels = [row.warehouse for row in data]
    targets = [row.target for row in data]
    actuals = [row.actual_sales for row in data]

    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Target"), "values": targets},
                {"name": _("Actual Sales"), "values": actuals}
            ]
        },
        "type": "bar",
        "colors": ["#fc4f51", "#78d6ff"]
    }
