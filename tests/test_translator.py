"""Tests for parsing, constant resolution, and XML output."""

import unittest
import xml.etree.ElementTree as element_tree

from configlang.translator import TranslationError, translate


class TranslatorTests(unittest.TestCase):
    """Exercise all language constructs and common diagnostics."""

    def test_numbers_strings_and_nested_dictionaries(self):
        source = """
        { name: [[router & switch]]; ratio: .25; exact: 60.0;
          nested: { count: -2e+3; }; }
        """
        root = element_tree.fromstring(translate(source))
        self.assertEqual(
            root.findtext(".//entry[@name='name']/string"), "router & switch"
        )
        self.assertEqual(root.findtext(".//entry[@name='ratio']/number"), ".25")
        self.assertEqual(
            root.findtext(".//entry[@name='exact']/number"), "60.0"
        )
        self.assertEqual(
            root.findtext(".//entry[@name='count']/number"), "-2e+3"
        )

    def test_constants_are_resolved_recursively(self):
        source = """
        port := 443;
        endpoint := [[secure]];
        { service: #(endpoint); listener: { port: #(port); }; }
        """
        root = element_tree.fromstring(translate(source))
        self.assertEqual(
            root.findtext(".//entry[@name='service']/string"), "secure"
        )
        self.assertEqual(root.findtext(".//entry[@name='port']/number"), "443")

    def test_comments_are_ignored(self):
        source = "% comment\n{ value: 1; } % tail"
        root = element_tree.fromstring(translate(source))
        self.assertEqual(root.findtext(".//number"), "1")

    def test_unknown_constant_fails(self):
        message = "неизвестная константа"
        with self.assertRaisesRegex(TranslationError, message):
            translate("{ value: #(missing); }")

    def test_constant_cycle_fails(self):
        with self.assertRaisesRegex(TranslationError, "цикл констант"):
            translate(
                "first := #(second); second := #(first); { value: #(first); }"
            )

    def test_duplicate_keys_fail(self):
        message = "повтор ключа"
        with self.assertRaisesRegex(TranslationError, message):
            translate("{ value: 1; value: 2; }")

    def test_duplicate_constants_fail(self):
        message = "повтор константы"
        with self.assertRaisesRegex(TranslationError, message):
            translate("value := 1; value := 2; { item: #(value); }")

    def test_root_dictionary_is_required(self):
        message = "один словарь"
        with self.assertRaisesRegex(TranslationError, message):
            translate("value := 1;")

    def test_invalid_syntax_has_line_and_column(self):
        message = "строка 1, столбец"
        with self.assertRaisesRegex(TranslationError, message):
            translate("{ value 1; }")


if __name__ == "__main__":
    unittest.main()
