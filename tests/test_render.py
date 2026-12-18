"""Render lab templates without connecting to devices or modifying output."""
import unittest
from pathlib import Path

from jinja2 import Environment, StrictUndefined

from lab import ROOT, devices, read_yaml

JINJA = Environment(undefined=StrictUndefined, keep_trailing_newline=True)


def render(source, **context):
    return JINJA.from_string(source).render(**context)


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.play, = read_yaml("playbooks/generate_config.yml")
        self.tasks = self.play["tasks"]

    def test_controller_only(self):
        self.assertEqual(self.play["connection"], "local")
        self.assertFalse(self.play["gather_facts"])
        variables = read_yaml("inventory/hosts.yml")["all"].get("vars", {})
        self.assertEqual(variables.get("ansible_connection", "local"), "local")
        self.assertNotIn("ansible_password", variables)
        self.assertEqual(set(self.play["hosts"].split(":")), {"routers", "switches"})

    def test_prepare_directory_before_render(self):
        prepare, generate = self.tasks
        self.assertEqual(prepare["ansible.builtin.file"]["state"], "directory")
        self.assertEqual(prepare["ansible.builtin.file"]["path"], "{{ output_dir }}")
        self.assertIn("ansible.builtin.template", generate)

    def test_saved_configs(self):
        spec = self.tasks[-1]["ansible.builtin.template"]
        playbook_dir = (ROOT / "playbooks").as_posix()
        output_dir = render(self.play["vars"]["output_dir"], playbook_dir=playbook_dir)
        expected = set()
        for group, host, _, data in devices():
            with self.subTest(host=host):
                src = render(spec["src"], playbook_dir=playbook_dir, group_names=[group])
                dest = render(spec["dest"], output_dir=output_dir, inventory_hostname=host)
                template = ROOT / "templates" / ("router_base.j2" if group == "routers" else "switch_base.j2")
                snapshot = ROOT / "output" / f"{host}.cfg"
                self.assertEqual(template, Path(src).resolve())
                self.assertEqual(snapshot, Path(dest).resolve())
                expected.add(snapshot)
                config = render(template.read_text(encoding="utf-8"), **data)
                self.assertMultiLineEqual(snapshot.read_text(encoding="utf-8").rstrip("\n"), config.rstrip("\n"))
        self.assertEqual(expected, set((ROOT / "output").glob("*.cfg")))
