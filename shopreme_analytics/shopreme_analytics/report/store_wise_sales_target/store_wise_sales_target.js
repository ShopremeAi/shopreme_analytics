// Copyright (c) 2026, Shopreme,inc and contributors
// For license information, please see license.txt

frappe.query_reports["Store-wise Sales Target"] = {
	// Enable native ERPNext Tree view
	"tree": true,
	"name_field": "warehouse",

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
	
	"formatter": function(value, row, column, data, default_formatter) {
		if (!row) return default_formatter(value, row, column, data);

		let formatted_val = default_formatter(value, row, column, data);

		// 1. Color-Code the Variance and % Achieved columns
		if (column.fieldname === "variance" || column.fieldname === "achieved_percentage") {
			let is_positive = false;
			
			if (column.fieldname === "variance" && value >= 0) is_positive = true;
			if (column.fieldname === "achieved_percentage" && value >= 100) is_positive = true;

			let color = is_positive ? "#28a745" : "#dc3545"; 
			formatted_val = `<span style="color: ${color}; font-weight: 600;">${formatted_val}</span>`;
		}

		// 2. Handle Parent Groups and Total Row
		if (row.is_group === 1 || row.warehouse === "Total" || value === "Total") {
			if (column.fieldname === "warehouse") {
				return `<b>${value}</b>`; 
			}
			return `<b>${formatted_val}</b>`;
		}

		// 3. Make 'Net Sales' clickable ONLY for child stores (Groups cannot filter POS easily)
		if (column.fieldname === "net_sales" && value > 0 && row.warehouse && row.is_group !== 1) {
			let safe_warehouse = row.warehouse.replace(/'/g, "\\'");
			let from_date = frappe.query_report.get_filter_value('from_date');
			let to_date = frappe.query_report.get_filter_value('to_date');

			let onclick_script = `frappe.route_options = {'warehouse': '${safe_warehouse}', 'docstatus': 1, 'posting_date': ['between', ['${from_date}', '${to_date}']]}; frappe.set_route('List', 'POS Invoice'); return false;`;

			return `<a href="#" onclick="${onclick_script}" style="color: var(--primary); font-weight: 500; text-decoration: underline;">${formatted_val}</a>`;
		}

		// 4. Fallback for physical store rows
		return formatted_val;
	}
};