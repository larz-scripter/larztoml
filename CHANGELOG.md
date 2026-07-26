# Changelog

## 0.1.0
First release. Pure Python (3.8+), zero dependencies.
- loads(): [tables], [[arrays of tables]], nested + dotted keys, typed values
  (basic/literal/multiline strings, int/float with _ and hex/oct/bin, inf/nan,
  bools, dates/datetimes/times), arrays (multi-line) + inline tables, comments.
- dumps(): serialize back to TOML (tables, array-of-tables, inline). 21 tests.
