// Copyright (c) 2026, Shopreme,inc and contributors
// For license information, please see license.txt

frappe.query_reports["Store-wise Sales Target"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.month_start(),
			"reqd": 1
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.month_end(),
			"reqd": 1
		}
	],

	"formatter": function (value, row, column, data, default_formatter) {
		// Safety check to prevent UI crashes
		if (!row) return default_formatter(value, row, column, data);

		// 1. Handle the Total Row (Prevents it from becoming a broken 404 link)
		if (row.warehouse === "Total" || value === "Total") {
			if (column.fieldname === "warehouse") {
				return `<b>${__("Total")}</b>`;
			}
			return `<b>${default_formatter(value, row, column, data)}</b>`;
		}

		// 2. The Net Sales Clickable Logic (Flattened script)
		if (column.fieldname === "net_sales" && value > 0 && row.warehouse) {
			let formatted_currency = default_formatter(value, row, column, data);
			let safe_warehouse = row.warehouse.replace(/'/g, "\\'");
			let from_date = frappe.query_report.get_filter_value('from_date');
			let to_date = frappe.query_report.get_filter_value('to_date');

			let onclick_script = `frappe.route_options = {'warehouse': '${safe_warehouse}', 'docstatus': 1, 'posting_date': ['between', ['${from_date}', '${to_date}']]}; frappe.set_route('List', 'POS Invoice'); return false;`;

			return `<a href="#" onclick="${onclick_script}" style="color: var(--primary); font-weight: 500; text-decoration: underline;">${formatted_currency}</a>`;
		}

		// 3. DEFAULT FALLBACK: This restores the native ERPNext Link behavior for your Store column!
		return default_formatter(value, row, column, data);
	}
};