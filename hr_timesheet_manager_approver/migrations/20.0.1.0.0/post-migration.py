# Copyright 2026 Moduon Team SL
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import SUPERUSER_ID, api
from odoo.tools import convert_file


def migrate(cr, version):
    # Up to 18.0, this module overwrote the domain of the core approver rule in a
    # noupdate block, so upgrading hr_timesheet keeps that outdated domain. Now the
    # module adds its own access, so restore the core one.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["ir.model.data"].search(
        [("module", "=", "hr_timesheet"), ("name", "=", "timesheet_line_rule_approver")]
    ).noupdate = False
    convert_file(env, "hr_timesheet", "security/ir.access.csv", None, mode="update")
