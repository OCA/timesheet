# Copyright 2018-2019 Brainbean Apps (https://brainbeanapps.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class TimesheetsAnalysisReport(models.Model):
    _inherit = "timesheets.analysis.report"

    # The search views of this report (e.g. in sale_timesheet) are derived from the
    # one of the timesheets, so it needs the fields added there
    role_id = fields.Many2one(comodel_name="project.role", string="Role", readonly=True)

    @api.model
    def _select(self):
        return (
            super()._select()
            + """,
            A.role_id AS role_id
        """
        )
