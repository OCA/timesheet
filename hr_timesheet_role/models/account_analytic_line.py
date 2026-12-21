# Copyright 2018-2019 Brainbean Apps (https://brainbeanapps.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountAnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    role_id = fields.Many2one(
        comodel_name="project.role",
        string="Role",
        required=False,
        domain="[('id', 'in', available_role_ids)]",
    )
    available_role_ids = fields.Many2many(
        comodel_name="project.role",
        compute="_compute_available_role_ids",
        export_string_translation=False,
    )
    is_role_required = fields.Boolean(
        related="project_id.is_timesheet_role_required",
    )
    limit_role_to_assignments = fields.Boolean(
        related="project_id.limit_role_to_assignments",
    )

    @api.constrains("project_id", "employee_id", "role_id")
    def _check_role_id(self):
        for line in self:
            if line.limit_role_to_assignments and not line._is_role_valid():
                raise ValidationError(
                    self.env._(
                        "%(employee)s can not act as %(role)s on %(project)s project",
                        employee=line.employee_id.name,
                        role=line.role_id.name or self.env._("unassigned"),
                        project=line.project_id.name,
                    )
                )

    @api.depends("project_id", "employee_id")
    def _compute_available_role_ids(self):
        ProjectRole = self.env["project.role"]
        for (project, employee), lines in self.grouped(
            lambda line: (line.project_id, line.employee_id)
        ).items():
            user = employee.user_id or self.env["res.users"].browse(
                self._default_user()
            )
            if project:
                roles = ProjectRole.get_available_roles(user, project)
            else:
                roles = ProjectRole.search(
                    [("company_id", "in", [False, user.company_id.id])]
                )
            lines.available_role_ids = roles

    @api.onchange("project_id", "employee_id")
    def _onchange_project_or_employee(self):
        self._validate_role()

    def _validate_role(self):
        for line in self:
            if line.project_id and line.employee_id:
                if not line._is_role_valid():
                    line.role_id = False

    def _is_role_valid(self):
        self.ensure_one()

        user_id = self.employee_id.user_id or self.env["res.users"].browse(
            self._default_user()
        )

        # If there's no role set, is_role_required defines if that's ok
        if not self.role_id:
            return not self.is_role_required

        # If nothing is set, any role would be invalid since there's no
        # way way to validate it.
        if not self.project_id or not user_id:  # pragma: no cover
            return False

        role_ids = self.env["project.role"].get_available_roles(
            user_id, self.project_id
        )
        return self.role_id in role_ids
