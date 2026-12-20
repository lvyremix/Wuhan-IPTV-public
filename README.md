# Wuhan IPTV

武汉电信 IPTV 频道映射与 XMLTV EPG 聚合项目。

## 当前功能

- `config/channel-map.json`：频道名称、分组、EPG ID 和映射来源。
- `scripts/check_epg.py`：检查频道 ID 是否存在于 XMLTV，并统计真正含有节目数据的频道。
- `scripts/merge_epg.py`：合并两份 XMLTV，主源优先，补充源只补充主源没有的频道 ID。
- GitHub Actions：定时下载、合并、检查，并将最新节目单发布到 `epg-data` 分支。

## 合并后的 EPG 地址

首次成功运行并发布后，播放器可使用以下稳定地址：

- 压缩版（推荐）：https://raw.githubusercontent.com/lvyremix/Wuhan-IPTV-public/epg-data/epg.xml.gz
- 未压缩版：https://raw.githubusercontent.com/lvyremix/Wuhan-IPTV-public/epg-data/epg.xml

压缩版始终保留全部已合并节目，两个地址都不变。未压缩版平时与压缩版内容相同；若超过 GitHub 的 100 MiB 单文件限制，则保留所有频道定义，按从前 24 小时到未来 7、3 或 1 天（选能放下的最长窗口）保留节目。需要完整节目范围时请使用压缩版。

## 数据来源与合并规则

- 主源：https://epg.wwwsta.com/download/e.xml.gz
- 主源下载失败时备用：https://epg.51zmt.top:8001/e.xml.gz
- 补充源：https://epg.ihomemix.com/epg-cn.xml.gz\n- 单频道补充：https://epg.pw/api/epg.xml?channel_id=586921（金色学堂）

合并规则：
1. 主源中的频道定义和节目数据优先。
2. 补充源仅追加主源不存在的频道 ID 及其节目。
3. 两个源出现相同频道 ID 时，不重复追加补充源数据。
4. 频道 ID 存在不代表一定有节目；校验报告会单独统计含节目数据的频道数。\n5. EPG.PW 当前只额外接入已核实有节目数据的金色学堂频道，不把未经确认的频道 ID 自动写入。

补充源公开频道列表可在 https://epg.ihomemix.com/ 查看。具体频道是否有有效节目，以每次 Actions 的合并校验结果为准。

## 频道映射说明

`channel-map.json` 中的 `tvg_id` 是供 M3U 频道使用的 EPG 标识。若频道映射使用补充源的 ID，播放列表中的对应频道也必须使用相同的 `tvg-id`，否则播放器无法按 ID 关联节目单。

本仓库不公开原始 M3U 播放地址。原始源可能包含家庭内网转发地址或 FCC 参数，请勿直接提交到公开仓库。\n\n可在自己的电脑上用映射文件修改本地 M3U 的 `tvg-id`，脚本不会上传或打印播放 URL：\n\n```bash\npython3 scripts/apply_channel_map.py your-original.m3u wuhan-mapped.m3u\n```\n\n脚本只修改能唯一确认的频道；名称歧义或未匹配的频道会原样保留，并在终端给出统计。

## 手动运行

进入 GitHub Actions，选择 **Check EPG coverage**，点击 **Run workflow**：

https://github.com/lvyremix/Wuhan-IPTV-public/actions/workflows/check-epg.yml

频道映射、脚本或工作流更新后会自动运行；此外每天北京时间约 06:23 自动更新一次，也可手动触发。

## 本地校验

```bash
python3 scripts/check_epg.py epg-merged.xml.gz
```

## 原始频道来源

原始频道信息参考 [MrEsquire/myiptv](https://github.com/MrEsquire/myiptv) 的 `wuhan-IPTV-FCC.m3u`。本项目仅整理频道元数据，不复制播放 URL。
