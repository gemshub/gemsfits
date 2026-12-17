# Tests

The tests need Python 3 and no other packages. Run them from the build folder:

```
ctest --output-on-failure
```

| File | What it tests |
|---|---|
| `test_gemfits.py` | Runs `gem-fits` on changed copies of the example `Resources/projects/Aqueous-Al`: G0 at T other than 25 C, linked interaction parameters, order of the interaction parameters, activity model values of the experiments, nested functions, statistics |
| `ejdb_records.cpp` | Helper program: reads and writes the records of an EJDB database |
| `test_qmake.py` | The ThermoFun folder that the qmake project files find. It is skipped if `qmake` is not found |

To run one file without CMake:

```
GEMFITS=/path/to/gem-fits EJDB_RECORDS=/path/to/ejdb_records python3 tests/test_gemfits.py
QMAKE=/path/to/qmake python3 tests/test_qmake.py
```

When you fix an error, add a test that fails before the fix. Compare two runs with each other, or use a tolerance:
the last digits can change with the compiler and the GEMS3K version.
