# Copyright 2018-2019 Brainbean Apps (https://brainbeanapps.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from lxml import etree, html

from odoo.exceptions import ValidationError
from odoo.tests import Form, new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestHrTimesheetRole(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.Company = cls.env["res.company"]
        cls.Project = cls.env["project.project"]
        cls.Role = cls.env["project.role"]
        cls.HrEmployee = cls.env["hr.employee"]
        cls.Assignment = cls.env["project.assignment"]
        cls.AccountAnalyticLine = cls.env["account.analytic.line"]

        cls.env.company.write(
            {
                "is_timesheet_role_required": True,
                "project_limit_role_to_assignments": False,
            }
        )
        cls.timesheet_user = new_test_user(
            cls.env, login="user", groups="hr_timesheet.group_hr_timesheet_user"
        )
        cls.employee = cls.HrEmployee.create(
            {"name": "Employee", "user_id": cls.timesheet_user.id}
        )
        cls.role_1 = cls.Role.create({"name": "Role 1"})
        cls.role_2 = cls.Role.create({"name": "Role 2"})

    @classmethod
    def _create_project(cls, name="Project", **values):
        return cls.Project.create({"name": name, **values})

    @classmethod
    def _assign(cls, project, role):
        return cls.Assignment.create(
            {
                "project_id": project.id,
                "role_id": role.id,
                "user_id": cls.timesheet_user.id,
            }
        )

    @classmethod
    def _create_line(cls, project, role=None, **values):
        return cls.AccountAnalyticLine.create(
            {
                "project_id": project.id,
                "role_id": role and role.id,
                "employee_id": cls.employee.id,
                "name": "Time Entry",
                **values,
            }
        )

    def test_defaults(self):
        project = self._create_project()
        self.assertTrue(project.is_timesheet_role_required)
        self._assign(project, self.role_1)
        line = self._create_line(project, self.role_1)
        self.assertEqual(line.role_id, self.role_1)

    def test_no_required_assignment(self):
        project = self._create_project(limit_role_to_assignments=True)
        with self.assertRaisesRegex(
            ValidationError, "Employee can not act as Role 1 on Project project"
        ):
            self._create_line(project, self.role_1)

    def test_no_required_role(self):
        project = self._create_project(limit_role_to_assignments=True)
        with self.assertRaisesRegex(
            ValidationError, "Employee can not act as unassigned on Project project"
        ):
            self._create_line(project)

    def test_no_role_allowed(self):
        project = self._create_project(is_timesheet_role_required=False)
        self.assertFalse(self._create_line(project).role_id)

    def test_no_assignment_allowed(self):
        project = self._create_project(company_id=self.env.company.id)
        line = self._create_line(project, self.role_1)
        self.assertEqual(line.role_id, self.role_1)

    def test_change_project(self):
        project_1 = self._create_project("Project 1", limit_role_to_assignments=True)
        project_2 = self._create_project("Project 2", limit_role_to_assignments=True)
        self._assign(project_1, self.role_1)
        self._assign(project_2, self.role_2)
        line = self._create_line(project_1, self.role_1)

        with Form(line, view="hr_timesheet.timesheet_view_form_user") as form:
            self.assertEqual(form.available_role_ids.ids, self.role_1.ids)
            form.project_id = project_2
            self.assertFalse(form.role_id)
            self.assertEqual(form.available_role_ids.ids, self.role_2.ids)
            form.role_id = self.role_2
        self.assertEqual(line.role_id, self.role_2)

    def test_creation_defaults(self):
        company = self.Company.create(
            {
                "name": "Company",
                "is_timesheet_role_required": False,
                "project_limit_role_to_assignments": True,
            }
        )
        self.env.user.company_ids |= company
        self.timesheet_user.company_ids |= company
        # One batch, so that each project has to follow its own company
        project, main_project = self.Project.create(
            [
                {"name": "Project", "company_id": company.id},
                {"name": "Main project", "company_id": self.env.company.id},
            ]
        )
        self.assertFalse(project.is_timesheet_role_required)
        self.assertTrue(main_project.is_timesheet_role_required)

        self._assign(project, self.role_1)
        employee = self.HrEmployee.create(
            {
                "company_id": company.id,
                "name": "Employee",
                "user_id": self.timesheet_user.id,
            }
        )
        line = self.AccountAnalyticLine.with_context(
            allowed_company_ids=(self.env.company | company).ids
        ).create(
            {
                "company_id": company.id,
                "project_id": project.id,
                "role_id": self.role_1.id,
                "employee_id": employee.id,
                "name": "Time Entry",
            }
        )
        line._onchange_project_or_employee()
        self.assertEqual(line.role_id, self.role_1)

    def test_available_roles(self):
        limited_project = self._create_project(limit_role_to_assignments=True)
        self._assign(limited_project, self.role_1)
        line = self.AccountAnalyticLine.new({"employee_id": self.employee.id})
        roles = self.role_1 | self.role_2
        self.assertEqual(line.available_role_ids._origin & roles, roles)
        line.project_id = limited_project
        self.assertEqual(line.available_role_ids._origin, self.role_1)

    def test_timesheet_user_form(self):
        """A user with no other rights than its own timesheets"""
        project = self._create_project(limit_role_to_assignments=True)
        self._assign(project, self.role_1)
        AccountAnalyticLine = self.AccountAnalyticLine.with_user(self.timesheet_user)
        with Form(
            AccountAnalyticLine.with_context(is_timesheet=True),
            view="hr_timesheet.hr_timesheet_line_form",
        ) as form:
            form.project_id = project
            self.assertEqual(form.available_role_ids.ids, self.role_1.ids)
            form.role_id = self.role_1
        self.assertEqual(form.record.employee_id, self.employee)
        self.assertEqual(form.record.role_id, self.role_1)

    def test_task_form(self):
        self.timesheet_user.groups_id |= self.env.ref("project.group_project_user")
        project = self._create_project(limit_role_to_assignments=True)
        self._assign(project, self.role_1)
        task = self.env["project.task"].create(
            {
                "name": "Task",
                "project_id": project.id,
                "user_ids": self.timesheet_user.ids,
            }
        )
        with Form(task.with_user(self.timesheet_user)) as form:
            with form.timesheet_ids.new() as line:
                self.assertEqual(line.available_role_ids.ids, self.role_1.ids)
                line.name = "Time Entry"
                line.role_id = self.role_1
        self.assertEqual(task.timesheet_ids.role_id, self.role_1)

    def test_project_sharing(self):
        """Portal collaborators can read timesheets, but they can not read roles"""
        portal_user = new_test_user(
            self.env, login="timesheet_portal", groups="base.group_portal"
        )
        project = self._create_project(privacy_visibility="portal")
        project.message_subscribe(partner_ids=portal_user.partner_id.ids)
        self.env["project.collaborator"].create(
            {"project_id": project.id, "partner_id": portal_user.partner_id.id}
        )
        line = self._create_line(project, self.role_1).with_user(portal_user)
        for xmlid in (
            "hr_timesheet.hr_timesheet_line_portal_tree",
            "hr_timesheet.timesheet_view_form_portal_user",
            "hr_timesheet.view_kanban_account_analytic_line_portal_user",
        ):
            with self.subTest(view=xmlid):
                view = self.env.ref(xmlid)
                arch = etree.fromstring(line.get_view(view.id, view.type)["arch"])
                specification = {
                    node.get("name"): {"fields": {"display_name": {}}}
                    if line._fields[node.get("name")].type == "many2one"
                    else {}
                    for node in arch.iter("field")
                }
                self.assertIn("project_id", specification)
                self.env.invalidate_all()
                self.assertTrue(line.web_read(specification))

    def test_report(self):
        """The role column is aligned with its header, next to the employee"""
        line = self._create_line(self._create_project(), self.role_1)
        content, _type = self.env["ir.actions.report"]._render_qweb_html(
            "hr_timesheet.report_timesheet", line.ids
        )
        table = html.fromstring(content).xpath("//table[.//th]")[0]
        headers = [th.text_content().strip() for th in table.xpath(".//th")]
        cells = [td.text_content().strip() for td in table.xpath(".//tbody/tr[1]/td")]
        self.assertEqual(headers[1:3], ["Employee", "Role"])
        self.assertEqual(cells[headers.index("Role")], "Role 1")

    def test_analysis_report(self):
        line = self._create_line(self._create_project(), self.role_1)
        self.env.flush_all()
        report = self.env["timesheets.analysis.report"].search(
            [("role_id", "=", self.role_1.id)]
        )
        self.assertEqual(report.ids, line.ids)
        self.assertEqual(report.role_id, self.role_1)
