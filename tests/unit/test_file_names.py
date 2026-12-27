# ABOUTME: Unit tests for the file naming rules: the name the Save dialog suggests, and the path a file
# ABOUTME: is saved to when its extension was left out.
import os
import tempfile
import unittest

from STLOrientExport.file_names import confirmed_path, part_name, safe_file_name, with_extension, without_version


class FileNamesTest(unittest.TestCase):
    def test_default_body_names_give_way_to_the_container_name(self):
        for default in ('Body1', 'Body12', 'Body3 (1)', None):
            with self.subTest(default):
                self.assertEqual(part_name(default, 'Cover'), 'Cover')

    def test_a_body_with_its_own_name_keeps_it(self):
        self.assertEqual(part_name('Lid', 'Cover'), 'Lid')
        self.assertEqual(part_name('Bodywork 2', 'Cover'), 'Bodywork 2')
        self.assertEqual(part_name('Body2 lid', 'Cover'), 'Body2 lid')

    def test_design_name_loses_only_its_version_number(self):
        self.assertEqual(without_version('Bracket v12'), 'Bracket')
        self.assertEqual(without_version('Adapter v2 v7'), 'Adapter v2')

    def test_characters_a_file_name_cannot_hold_are_replaced(self):
        self.assertEqual(safe_file_name('M3 x 10/12'), 'M3 x 10_12')
        self.assertEqual(safe_file_name('a\\b:c*d?e"f<g>h|i'), 'a_b_c_d_e_f_g_h_i')
        self.assertEqual(safe_file_name('Größe 盖子'), 'Größe 盖子')
        self.assertEqual(safe_file_name('Lid. '), 'Lid')  # Windows drops a trailing dot or space

    def test_extension_is_added_unless_it_is_there(self):
        for typed, saved in (('lid.stl', 'lid.stl'), ('lid.STL', 'lid.STL'), ('lid', 'lid.stl'),
                             ('lid.3mf', 'lid.3mf.stl'), ('Plate v1.2', 'Plate v1.2.stl')):
            with self.subTest(typed):
                self.assertEqual(with_extension(typed, '.stl'), saved)

    def test_confirmed_path_asks_only_when_the_save_dialog_could_not(self):
        cases = (  # chosen, lid.stl exists, answer, file to save, names asked about
            ('lid', False, None, 'lid.stl', []),
            ('lid.stl', True, None, 'lid.stl', []),
            ('lid', True, True, 'lid.stl', ['lid.stl']),
            ('lid', True, False, None, ['lid.stl']),
        )
        for chosen, exists, answer, saved, expected_names in cases:
            with self.subTest(chosen=chosen, exists=exists, answer=answer), tempfile.TemporaryDirectory() as folder:
                if exists:
                    open(os.path.join(folder, 'lid.stl'), 'w').close()
                asked = []

                def ask_replace(name):
                    asked.append(name)
                    return answer

                path = confirmed_path(os.path.join(folder, chosen), '.stl', ask_replace)
                self.assertEqual(path, saved and os.path.join(folder, saved))
                self.assertEqual(asked, expected_names)
