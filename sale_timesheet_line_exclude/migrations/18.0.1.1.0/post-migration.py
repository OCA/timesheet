# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

"""Drop the Sale Order Item of timesheets flagged as non-billable.

Legacy data can have ``exclude_from_sale_order`` set while the timesheet
still points to a Sale Order Item: the field is only recomputed for
timesheets that are not edited manually and not invoiced yet, so a direct
SQL update or a row migrated from 14.0 keeps the old link.  The stale link
made ``qty_delivered`` of the Sale Order Item count those hours, so the
"Create Invoice" wizard billed them again while they were already linked to
their original invoice.

The repair is idempotent: it only touches flagged lines that still have a
Sale Order Item, and it resets ``is_so_line_edited`` so that unchecking the
flag can restore the automatic Sale Order Item.
"""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        """
        SELECT DISTINCT so_line
        FROM account_analytic_line
        WHERE exclude_from_sale_order
          AND so_line IS NOT NULL
        """
    )
    sale_line_ids = [row[0] for row in cr.fetchall()]
    cr.execute(
        """
        UPDATE account_analytic_line
        SET so_line = NULL,
            order_id = NULL,
            is_so_line_edited = FALSE
        WHERE exclude_from_sale_order
          AND so_line IS NOT NULL
        """
    )
    env = api.Environment(cr, SUPERUSER_ID, {})
    timesheets = env["account.analytic.line"].search(
        [("exclude_from_sale_order", "=", True)]
    )
    env.add_to_compute(timesheets._fields["timesheet_invoice_type"], timesheets)
    sale_lines = env["sale.order.line"].browse(sale_line_ids)
    env.add_to_compute(sale_lines._fields["qty_delivered"], sale_lines)
    env.flush_all()
    # Mark the stored fields depending on qty_delivered (qty_to_invoice,
    # invoice_status, ...): recomputing qty_delivered directly does not
    # invalidate them.
    sale_lines.modified(["qty_delivered"])
    env.flush_all()
