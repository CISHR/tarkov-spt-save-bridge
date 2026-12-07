# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from 超级地狱传.fika import find_fika_config, read_fika_network


class FikaConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "SPT_Runtime")
        self.config_dir = os.path.join(
            self.root, "user", "mods", "fika-server", "assets", "configs"
        )
        os.makedirs(self.config_dir)
        self.path = os.path.join(self.config_dir, "fika.jsonc")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_find_from_server_path(self):
        self.write("{}")
        found = find_fika_config(os.path.join(self.root, "SPT.Server.exe"))
        self.assertEqual(os.path.normcase(found), os.path.normcase(self.path))

    def test_find_from_profile_dir(self):
        self.write("{}")
        profiles = os.path.join(self.root, "user", "profiles")
        os.makedirs(profiles)
        found = find_fika_config("", profiles)
        self.assertEqual(os.path.normcase(found), os.path.normcase(self.path))

    def test_reads_nested_network_with_jsonc(self):
        self.write(
            """
            {
              // FIKA 只会读这些字段，apiKey 不会被本程序读取或记录
              "server": {
                "SPT": {
                  "http": {
                    "backendIp": "112.17.30.188",
                    "backendPort": 64542,
                    "ip": "0.0.0.0",
                    "port": 64542,
                  },
                },
              },
            }
            """
        )
        network = read_fika_network(os.path.join(self.root, "SPT.Server.exe"))
        self.assertIsNotNone(network)
        self.assertEqual(network.backend_ip, "112.17.30.188")
        self.assertEqual(network.backend_port, 64542)
        self.assertEqual(network.http_ip, "0.0.0.0")
        self.assertEqual(network.http_port, 64542)

    def test_old_flat_schema_falls_back_to_http(self):
        self.write(
            '{"server":{"backendIp":"10.2.3.4","backendPort":64600,'
            '"ip":"127.0.0.1","port":64601}}'
        )
        network = read_fika_network(os.path.join(self.root, "SPT.Server.exe"))
        self.assertIsNotNone(network)
        self.assertEqual(network.backend_ip, "10.2.3.4")
        self.assertEqual(network.backend_port, 64600)
        self.assertEqual(network.http_ip, "127.0.0.1")
        self.assertEqual(network.http_port, 64601)

    def test_invalid_file_returns_none(self):
        self.write("{ this is not jsonc")
        self.assertIsNone(read_fika_network(os.path.join(self.root, "SPT.Server.exe")))

    def test_read_does_not_modify_file(self):
        self.write('{"server":{"SPT":{"http":{"backendIp":"10.1.2.3","backendPort":64542}}}}')
        with open(self.path, "rb") as handle:
            before = handle.read()
        read_fika_network(os.path.join(self.root, "SPT.Server.exe"))
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), before)

    def test_missing_file_returns_none(self):
        self.assertIsNone(read_fika_network(os.path.join(self.root, "SPT.Server.exe")))
