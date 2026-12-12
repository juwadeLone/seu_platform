@echo off
rem LayoutECC desktop packer. Run from code\layout_ecc_sim
rem Output: dist\LayoutECC_StrikeViewer.exe
rem Packaging list (--add-data) MUST match LayoutECC_StrikeViewer.spec datas; this bat is the build entry.
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name LayoutECC_StrikeViewer ^
  --icon desktop\icon.ico ^
  --add-data layout_ecc\webapp;layout_ecc\webapp ^
  --add-data data\layout\p1_ooc_win\primitive_map.csv;data\layout\p1_ooc_win ^
  --add-data data\weibull_7series_measured.json;data ^
  --add-data data\effects_coverage.json;data ^
  --add-data data\proton_7series_sigma_E.json;data ^
  --add-data data\tid\README.md;data\tid ^
  --add-data data\rpm_grid_calibration.json;data ^
  --add-data data\golden;data\golden ^
  --add-data ..\..\experiments\fault_injection_1024\common\python;experiments\fault_injection_1024\common\python ^
  --add-data ..\..\experiments\fault_injection_1024\projects\P1;experiments\fault_injection_1024\projects\P1 ^
  --add-data desktop\orbit_env.py;. ^
  --add-data space_env;space_env ^
  --paths . ^
  desktop\app.py
