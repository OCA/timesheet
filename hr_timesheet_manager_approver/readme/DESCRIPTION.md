This module extends the standard timesheet approver rules so that a user with the
group *User: all timesheets* can also manage the timesheets of their subordinate
employees (i.e. employees whose *Manager* field points to the approver).

It adds an access for that group with the domain
``('employee_id.parent_id.user_id', '=', user.id)``, on top of the standard
``timesheet_line_rule_approver`` access.
