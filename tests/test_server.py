"""End to end over real stdio, as an MCP client would use it."""
import asyncio
import os
import sys

import openpyxl
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_full_flow(tmp_path):
    async def go():
        exe = os.environ.get("VILLA_TEST_EXE")  # set to test the packaged Windows server
        params = StdioServerParameters(command=exe or sys.executable, args=[] if exe else ["-m", "villa_landscape.server"], env=os.environ | {"VILLA_MCP_OUTPUT": str(tmp_path)})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = {t.name for t in (await s.list_tools()).tools}
            assert len(tools) == 16 and all(t.startswith("villa_") for t in tools)
            made = await s.call_tool("villa_create_project", dict(inputs=dict(
                name="فيلا تجريبية", country="السعودية", site_width=20, site_depth=30, setbacks=dict(front=5, back=8, left=2, right=2),
                floors=2, trees=8, light_points=12, eto_mm_day=10)))
            assert not made.is_error, made.content
            pid = made.structured_content["project_id"]
            priced = await s.call_tool("villa_price_project", dict(project_id=pid, country="SA"))
            assert not priced.is_error, priced.content
            rev = await s.call_tool("villa_revise_project", dict(project_id=pid, changes=dict(trees=10, materials=dict(floor_main="marble")),
                                                               room_changes=[dict(name="Office", floor=0, area=12, kind="office")]))
            assert not rev.is_error, rev.content
            diff = {d["code"]: d["change"] for d in rev.structured_content["quantity_changes"]}
            assert rev.structured_content["revision"] == 2 and diff["TREE_SMALL"] == 2 and diff["MARBLE"] > 0
            for tool, args in (("villa_export_map", dict(location="26.42, 50.09")), ("villa_cad_script", dict(app="sketchup"))):
                done = await s.call_tool(tool, dict(project_id=pid) | args)
                assert not done.is_error, done.content
            lib = await s.call_tool("villa_export_blocks", {})
            assert not lib.is_error and len(lib.structured_content["blocks"]) == 38, lib.content
            hunter = await s.call_tool("villa_list_irrigation_products", dict(brand="Hunter", kind="valve"))
            assert {p["model"] for p in hunter.structured_content["products"]} == {"PGV", "ICV", "IBV"}
            asked = await s.call_tool("villa_material_questions", dict(country="SA"))
            assert len(asked.structured_content["questions"]) == 9
            again = await s.call_tool("villa_create_project", dict(inputs=dict(name="فيلا تجريبية", country="SA", site_width=20, site_depth=30)))
            assert again.is_error
            bad = await s.call_tool("villa_price_project", dict(project_id="../../etc", country="SA"))
            assert bad.is_error
            return priced.structured_content
    res = asyncio.run(go())
    assert res["currency"] == "SAR" and "PLANTING_BED" in res["unpriced"]
    ws = openpyxl.load_workbook(res["file"])["BOQ"]
    assert any(str(c.value).startswith("=ROUND") for c in ws["H"])
