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

		// Get the standard Frappe formatted value first (handles currency symbols, decimals, etc.)
		let formatted_val = default_formatter(value, row, column, data);

		// 1. Color-Code the Variance and % Achieved columns
		if (column.fieldname === "variance" || column.fieldname === "achieved_percentage") {
			let is_positive = false;

			// Check if Variance is $0 or greater, OR if Achieved is 100% or greater
			if (column.fieldname === "variance" && value >= 0) is_positive = true;
			if (column.fieldname === "achieved_percentage" && value >= 100) is_positive = true;

			// Apply standard hex colors (Hex is safer than CSS variables for PDF exports)
			let color = is_positive ? "#28a745" : "#dc3545"; // Green or Red

			formatted_val = `<span style="color: ${color}; font-weight: 600;">${formatted_val}</span>`;
		}

		// 2. Handle the Total Row (Prevents it from becoming a broken 404 link)
		if (row.warehouse === "Total" || value === "Total") {
			if (column.fieldname === "warehouse") {
				return `<b>${__("Total")}</b>`;
			}
			// This will also apply the bolding to our newly colored metrics!
			return `<b>${formatted_val}</b>`;
		}

		// 3. Default fallback for standard columns (Store Name, Targets, etc.)
		return formatted_val;
	}
};