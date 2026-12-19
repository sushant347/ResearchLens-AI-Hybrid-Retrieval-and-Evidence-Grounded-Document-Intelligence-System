from product.library import Library


def test_duplicate_keys_isolate_only_the_ambiguous_manifest(tmp_path):
    lib = Library(tmp_path)
    bad = lib.create("one")
    good = lib.create("two")
    file = lib.folder(bad) / "collection.json"
    altered = '{"name":"conflict",' + file.read_text(encoding="utf8")[1:]
    file.write_text(altered, encoding="utf8")
    reopened = Library(tmp_path)
    assert reopened.unavailable == [bad["id"]]
    assert reopened.get(good["id"]) == good
    assert file.read_text(encoding="utf8") == altered
