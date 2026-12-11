# Copyright 2026 Innovara Ltd - Manuel Fombuena
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestHrTimesheetPortal(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.portal_user = new_test_user(
            cls.env,
            login="hr_timesheet_portal_user",
            groups="base.group_portal,hr_timesheet_portal.group_hr_timesheet_portal",
        )
        cls.employee = cls.env["hr.employee"].create(
            {"name": "Portal Employee", "user_id": cls.portal_user.id}
        )
        Project = cls.env["project.project"]
        Task = cls.env["project.task"]
        cls.project = Project.create(
            {
                "name": "Portal Project",
                "privacy_visibility": "portal",
                "allow_timesheets": True,
            }
        )
        cls.task = Task.create({"name": "Portal Task", "project_id": cls.project.id})
        cls.task.message_subscribe(partner_ids=cls.portal_user.partner_id.ids)
        # Portal-visible too, but not followed by the portal user
        cls.other_project = Project.create(
            {
                "name": "Other Project",
                "privacy_visibility": "portal",
                "allow_timesheets": True,
            }
        )
        cls.other_task = Task.create(
            {"name": "Other Task", "project_id": cls.other_project.id}
        )
        # Someone else logging time on the followed task
        cls.other_user = new_test_user(
            cls.env, login="hr_timesheet_portal_other", groups="base.group_user"
        )
        cls.other_employee = cls.env["hr.employee"].create(
            {"name": "Other Employee", "user_id": cls.other_user.id}
        )

    def _line_values(self, task, **values):
        return {
            "name": "/",
            "project_id": task.project_id.id,
            "task_id": task.id,
            "account_id": task.project_id.account_id.id,
            "user_id": self.portal_user.id,
            "unit_amount": 0,
            **values,
        }

    def test_portal_user_manages_lines_on_followed_task(self):
        lines = self.env["account.analytic.line"].with_user(self.portal_user)
        line = lines.create(self._line_values(self.task))
        line.write({"name": "Portal line", "unit_amount": 2})
        self.assertEqual(line.sudo().name, "Portal line")
        self.assertEqual(line.sudo().unit_amount, 2)
        line.unlink()
        self.assertFalse(line.sudo().exists())

    def test_portal_user_cannot_create_lines_on_other_task(self):
        lines = self.env["account.analytic.line"].with_user(self.portal_user)
        with self.assertRaises(AccessError):
            lines.create(self._line_values(self.other_task))

    def test_portal_user_cannot_edit_lines_on_other_task(self):
        line = self.env["account.analytic.line"].create(
            self._line_values(self.other_task, employee_id=self.employee.id)
        )
        with self.assertRaises(AccessError):
            line.with_user(self.portal_user).write({"unit_amount": 3})
        with self.assertRaises(AccessError):
            line.with_user(self.portal_user).unlink()

    def _other_line_values(self, task, **values):
        return self._line_values(
            task,
            employee_id=self.other_employee.id,
            user_id=self.other_user.id,
            **values,
        )

    def test_portal_user_reads_lines_of_others_on_followed_task(self):
        line = self.env["account.analytic.line"].create(
            self._other_line_values(self.task, name="Other line")
        )
        self.assertEqual(line.with_user(self.portal_user).name, "Other line")

    def test_portal_user_cannot_delete_lines_of_others(self):
        line = self.env["account.analytic.line"].create(
            self._other_line_values(self.task)
        )
        with self.assertRaises(AccessError):
            line.with_user(self.portal_user).unlink()

    def test_portal_user_cannot_create_lines_for_others(self):
        lines = self.env["account.analytic.line"].with_user(self.portal_user)
        with self.assertRaises(AccessError):
            lines.create(self._other_line_values(self.task))

    def test_portal_user_cannot_give_own_lines_to_others(self):
        line = (
            self.env["account.analytic.line"]
            .with_user(self.portal_user)
            .create(self._line_values(self.task))
        )
        with self.assertRaises(AccessError):
            line.write({"employee_id": self.other_employee.id})

    def test_portal_tour(self):
        self.start_tour(
            f"/my/tasks/{self.task.id}",
            "hr_timesheet_portal_tour",
            login=self.portal_user.login,
        )
        self.assertFalse(
            self.env["account.analytic.line"].search(
                [("task_id", "=", self.task.id), ("name", "=", "Portal tour line")]
            )
        )

    def test_portal_tour_error(self):
        user = new_test_user(
            self.env,
            login="hr_timesheet_portal_no_employee",
            groups="base.group_portal,hr_timesheet_portal.group_hr_timesheet_portal",
        )
        self.task.message_subscribe(partner_ids=user.partner_id.ids)
        # The server refusing to create the line is expected here
        with mute_logger("odoo.http"):
            self.start_tour(
                f"/my/tasks/{self.task.id}",
                "hr_timesheet_portal_error_tour",
                login=user.login,
            )
        self.assertFalse(
            self.env["account.analytic.line"].search([("task_id", "=", self.task.id)])
        )
