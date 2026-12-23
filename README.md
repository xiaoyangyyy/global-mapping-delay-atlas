# Global Mapping Delay Atlas

**全球地表变化与 OpenStreetMap 建筑首次记录时间差，2007–2026 年。** 本项目将不透水面变化与 OSM 历史建筑记录对齐到 0.001° × 0.001° 的经纬度网格。研究样本包括 276,011,317 个有信号的网格，每个网格保留 20 年的记录。

**[下载全球网格主表与逐年明细 · GitHub Releases](https://github.com/xiaoyangyyy/global-mapping-delay-atlas/releases/tag/v1.0.0)** · **[按年份下载与自动校验](DOWNLOAD.md)**。完整数据共 25.86 GB。每个 ZIP 均可独立解压。按年份下载对应的所有 `panel-年份-序号.zip`，按网格分析则下载所有 `grid-序号.zip`。配套字典和查询脚本在 [metadata.zip](https://github.com/xiaoyangyyy/global-mapping-delay-atlas/releases/download/v1.0.0/metadata.zip) 中。

仓库提供可直接分析的全球、国家和城市年度汇总，另附网格样本、处理代码和全量运行的核对记录。5,520,226,340 行网格年度明细随 Release 分发。原始影像和 OSM 全历史需从源站获取。只读 CSV 无需运行全球下载流程。

## 先看一个网格

尼日利亚拉各斯的网格 `30089703358` 在 2005 年首次出现不透水像元，2018 年累计达到 3 个像元，2022 年首次出现合格的 OSM 建筑轮廓。两次事件相差 **4 年**。地表信号可能来自道路或停车场，格内建筑也可能属于不同对象，不能据此推断单栋建筑的竣工日期。

| 数据 | 内容 |
| --- | --- |
| [拉各斯主表](data/Lagos-grid.csv) · [逐年明细](data/Lagos-panel-2007-2026.csv) | 4 个网格、80 行年度记录，分别展示 OSM 较晚、同年、较早和截至快照仍未收录的情况 |
| [雷克雅未克样本](data/example_grid_20years.csv) | 一个网格的完整时间序列 |
| [全球](data/global_annual.csv) · [国家](data/country_id_annual.csv) · [城市](data/city_id_annual.csv) | 各年研究网格数、人口估计、夜间灯光、地表与 OSM 事件。编号 0 表示未匹配 |
| [时间差分布](data/baseline/cohorts.csv) · [基础事件年表](data/baseline/global_annual.csv) | 按地表达标年、OSM 首次记录年和状态分组的网格数，以及各年事件总量 |
| [2015 人口换版对比](data/population_2015_comparison.csv) · [边界覆盖](data/boundary_coverage.csv) | 人口估计在相同网格上的差异和空间匹配抽查 |
| [输入清单](data/input_manifest.csv) · [明细分区清单](data/panel_inventory.csv) · [全量核对记录](data/VERIFIED.json) | 辅助数据来源、文件摘要、各分区行数与体积、全量运行范围 |

## 解读与复核

- `delay_years = osm_year - isa_year`。两次事件均可观测且不早于 2007 年时才计算。负值保留。同年只表示年份相同。
- `right_censored` 表示已达到地表阈值，但截至快照还没有合格的 OSM 建筑轮廓。时间差留空，`min_full_years_unmapped` 给出已等待的完整年数下限。
- 2007 年 OSM 早期记录有缺漏，2026 年截至 12 月 14 日 01:00:01 UTC。GISA-new 截至 2021 年，夜光截至 2024 年。后续缺测值留空。人口在 2015 年换版，近年含模型预测。样本网格人口不能充当行政区人口总数。
- 在仓库根目录运行 `python check_data.py` 可离线核对汇总、分区清单和样本。该检查仅使用 Python 标准库。

在 DuckDB 中按首次达标年份比较各类网格数量，可直接查询仓库内的 CSV。

```sql
SELECT isa_year, status, sum(grid_count) AS grids
FROM read_csv_auto('data/baseline/cohorts.csv')
WHERE isa_year BETWEEN 2007 AND 2021
GROUP BY isa_year, status
ORDER BY isa_year, status;
```

## 全球处理流程

[基础数据说明](使用说明.md) 和 [年度面板说明](enriched/使用说明.md) 记录完整运行目录中的字段、计算口径和查询方法。说明中的本机启动文件、进度和目录均指原运行环境。仓库内的 `data/` 是单独导出的结果，不能用作运行检查点。

处理脚本针对 Windows x64、Python 3.11 和指定版本的源数据。全量重建需要独立的大容量工作目录，仅 OSM 历史文件就约 166 GB。下列步骤用于全量重建，会下载大型数据。开始前需确认磁盘空间并配置支持 C11 的 Windows 编译工具。

1. 在仓库根目录执行 `python -m pip install -r requirements.txt`，创建 `raw/enrich`、`outputs` 和 `work/tmp` 目录。用 x64 编译器将 `work/decode.c` 编译为 `work/decode.dll`，例如在支持 C11 的 Visual Studio 开发者命令行中执行 `cl /O2 /std:c11 /LD work\decode.c /Fe:work\decode.dll`。
2. 运行 `python work/driver.py`。确认 `outputs/COMPLETE.json` 生成后可通过 [panel.sql](panel.sql) 查询基础结果。
3. 依次运行 `work/enrich/` 中的 `country.py`、`history.py`、`names.py`、`cityfetch.py`、`fetch.py`、`bounds.py`。完成后运行 `python work/enrich/supervise.py` 生成年度面板并核对。
4. 在 `enriched/VERIFIED.json` 生成后，依次运行同目录脚本组 `work/enrich/` 中的 `bridge.py`、`verify_geography.py`、`manifest.py`、`delivery_check.py` 和 `catalog.py`。完整数据可通过 [query.sql](enriched/query.sql) 或生成的 DuckDB 目录查询。

## 来源和使用条件

OSM 数据 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，依 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。OSM 衍生数据库按 ODbL 1.0 共享。项目筛选历史建筑标签、按首个顶点位置归格并按年汇总。地表数据来自 Ren、Huang、Yang、Zhou 的 [GISA-new](https://doi.org/10.5281/zenodo.14848113)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)），已解码、归格并计算累计阈值。

人口来自 WorldPop Global 1 和 Global 2，夜光来自 Li 等的 [Harmonized NTL v10](https://doi.org/10.6084/m9.figshare.9828827.v10)。空间参照采用 geoBoundaries、CShapes、GHSL 和联合国 WUP。详见[来源与版本](enriched/使用说明.md#来源和版本)。各来源保留各自的署名和使用条件。
