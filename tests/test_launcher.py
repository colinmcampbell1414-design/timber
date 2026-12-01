"""The desktop launcher's folder choice (timber.py): a portable TIMBER.exe can point at the project folder."""

import timber


def test_portable_exe_uses_the_project_folder_named_in_portable_txt(tmp_path):
    project = tmp_path / "timber"
    (project / "data").mkdir(parents=True)
    marker = tmp_path / "portable.txt"
    marker.write_text("This file makes TIMBER portable.\nproject folder: " + str(project) + "\n", encoding="utf-8-sig")
    assert timber.project_folder(marker) == project


def test_portable_exe_keeps_its_own_folder_without_a_valid_project_line(tmp_path):
    marker = tmp_path / "portable.txt"
    marker.write_text("This file makes TIMBER portable.\n", encoding="utf-8")
    assert timber.project_folder(marker) is None
    marker.write_text("project folder: " + str(tmp_path / "moved_away") + "\n", encoding="utf-8")
    assert timber.project_folder(marker) is None  # folder gone (copied to another computer): use the exe's own folder
