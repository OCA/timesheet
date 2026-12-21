# Copyright 2018-2019 Brainbean Apps (https://brainbeanapps.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    is_timesheet_role_required = fields.Boolean(
        string="Timesheet Role Required",
        default=lambda self: self._default_is_timesheet_role_required(),
    )

    @api.model
    def _default_is_timesheet_role_required(self):
        company = self.env["res.company"].browse(
            self._context.get("company_id", self.env.user.company_id.id)
        )
        return company.is_timesheet_role_required

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("company_id") and "is_timesheet_role_required" not in vals:
                company = self.env["res.company"].browse(vals["company_id"])
                vals["is_timesheet_role_required"] = company.is_timesheet_role_required
        return super().create(vals_list)
