# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests.common import new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestStockPickingStage(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env,
            login="picking_stage_manager",
            groups="stock.group_stock_manager",
            context={"no_reset_password": True},
        )
        cls.user = new_test_user(
            cls.env,
            login="picking_stage_user",
            groups="stock.group_stock_user",
            context={"no_reset_password": True},
        )
        cls.stages = cls.env["stock.picking.stage"]
        cls.first = cls.stages.create({"name": "Packing", "code": "PACK", "color": 2})
        cls.second = cls.stages.create({"name": "Ready", "code": "READY", "color": 3})
        cls.picking = cls.env["stock.picking"].create(
            {
                "picking_type_id": cls.env.ref("stock.picking_type_internal").id,
                "location_id": cls.env.ref("stock.stock_location_stock").id,
                "location_dest_id": cls.env.ref("stock.stock_location_stock").id,
            }
        )

    def test_manager_can_manage_stages(self):
        stages = self.stages.with_user(self.manager)
        self.assertFalse(stages.env.su)
        stage = stages.create({"name": "Inspection", "code": "CHECK"})
        self.assertTrue(1 <= stage.color <= 11)
        stage.write({"code": "CHECKED", "color": 4})
        self.assertEqual(stage.code, "CHECKED")
        stage.unlink()
        self.assertFalse(stage.exists())

    def test_inventory_user_can_assign_change_and_clear_stage(self):
        picking = self.picking.with_user(self.user)
        self.assertFalse(picking.env.su)
        self.assertFalse(self.user.has_group("stock.group_stock_manager"))
        for stage in (self.first, self.second):
            picking.stage_id = stage
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertEqual(picking.stage_id, stage)
            self.assertEqual(picking.stage_code, stage.code)
            self.assertEqual(picking.stage_color, stage.color)
        picking.stage_id = False
        self.assertFalse(picking.stage_id)
        self.assertFalse(picking.stage_code)

    def test_inventory_user_cannot_manage_stage_definitions(self):
        stage = self.first.with_user(self.user)
        stage.read(["name", "code", "color"])
        for operation in (
            lambda: self.stages.with_user(self.user).create({"name": "Forbidden"}),
            lambda: stage.write({"code": "FORBIDDEN"}),
            stage.unlink,
        ):
            with self.assertRaises(AccessError), self.cr.savepoint():
                operation()

    def test_stage_updates_and_empty_code(self):
        self.picking.stage_id = self.first
        self.first.write({"code": "READY FOR QUALITY INSPECTION", "color": 7})
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(self.picking.stage_code, self.first.code)
        self.assertEqual(self.picking.stage_color, 7)
        self.first.code = False
        self.assertFalse(self.picking.stage_code)

    def test_inventory_user_form_contains_stage_and_ribbon(self):
        result = self.picking.with_user(self.user).get_view(
            view_id=self.env.ref("stock.view_picking_form").id,
            view_type="form",
        )
        architecture = etree.fromstring(result["arch"])
        for name in ("stage_id", "stage_code", "stage_color"):
            self.assertTrue(architecture.xpath(".//field[@name=$name]", name=name))
        self.assertTrue(architecture.xpath(".//widget[@name='picking_stage_ribbon']"))
