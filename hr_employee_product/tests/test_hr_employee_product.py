# Copyright 2015-17 Eficent Business and IT Consulting Services S.L.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0).

from odoo.tests import common


class TestHrEmployeeProduct(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.res_users_model = cls.env["res.users"].with_context(no_reset_password=True)
        cls.grp_user = cls.env.ref("base.group_user")
        cls.grp_hr_manager = cls.env.ref("hr.group_hr_manager")
        cls.company = cls.env.ref("base.main_company")

        cls.user1 = cls._create_user("user1", [cls.grp_user], cls.company)
        cls.user2 = cls._create_user("user2", [cls.grp_hr_manager], cls.company)

        cls.Product = cls.env["product.product"]
        cls.product_1 = cls.Product.create(
            {
                "name": "Marc",
                "type": "service",
                "default_code": "M-1",
                "list_price": 40.0,
                "standard_price": 20.0,
                "is_employee": True,
            }
        )

    @classmethod
    def _create_user(cls, login, groups, company, context=None):
        """Create a user."""
        group_ids = [group.id for group in groups]
        user = cls.res_users_model.create(
            {
                "name": "Test User",
                "login": login,
                "password": "demo",
                "email": "test@yourcompany.com",
                "company_id": company.id,
                "company_ids": [(4, company.id)],
                "group_ids": [(6, 0, group_ids)],
            }
        )

        return user

    def test_01_hr_employee_product(self):
        product_list1 = (
            self.Product.sudo().with_user(self.user1).search([]).mapped("name")
        )
        product_list2 = (
            self.Product.sudo().with_user(self.user2).search([]).mapped("name")
        )

        self.assertLess(
            len(product_list1),
            len(product_list2),
            "User1 shouldhave less products in the list",
        )
        self.assertNotIn("Marc", product_list1)
        self.assertIn("Marc", product_list2)
