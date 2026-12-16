# 完整抖音适配器验收映射

本表将规格 A01–A36 映射到公开行为测试；离线通过不等于平台实时接口永远可用。测试替身只用于外部网络/浏览器/工具边界，媒体由真实 FFmpeg/ffprobe 处理

| 规格项 | 实际覆盖 | 证据入口 |
|---|---|---|
| A01 | 隔离全新安装、中文空格路径、实际命令注册 | test_runtime、test_installer_runtime、test_acceptance_edges |
| A02 | 完整 Skill 真实移动，经目录链接解析 SKILL.md 再安装，已有成果保留 | test_acceptance_edges.test_complete_skill_relocation_via_symlink_preserves_installed_results |
| A03 | 缺Python/依赖/媒体工具明确失败，不擅自部署 | test_runtime、test_installer_runtime |
| A04 | 同版本复用且仍做健康检查，损坏环境不报就绪 | test_installer_runtime.test_runtime_options_persist_and_identical_code_is_rechecked |
| A05 | 实际hash和缺失/额外/修改检测，拒覆盖及备份 | 原test_regressions及test_installer_runtime |
| A06 | 代码、marker、隔离环境失败恢复，非目标站点和既有数据保留 | test_installer_runtime 的 validation/pip 回滚用例；本版新增v1任务状态，不做旧状态格式迁移 |
| A07 | dry-run缺产物及携带build/install-deps仍不写入 | test_installer_runtime 的 dry_run 用例 |
| A08 | ID、官方长短链、允许官方跳转与拒私网/非官方跳转 | test_content |
| A09 | HTTP错误页/截断文件拒作媒体，类型及完整解码检查 | test_download、test_gallery |
| A10 | 资料查询不下媒体，preview不建媒体库 | test_content、test_download |
| A11 | 65作品4页，旧置顶、同秒、跨页重复后稳定排序 | test_works、test_acceptance_edges |
| A12 | 最近N、日期时区整日/精确边界、序号、ID与缺失归属 | test_works、test_acceptance_edges.test_shanghai_midnight_latest_n_and_missing_id_receipt |
| A13 | 预算、重复游标、作者异常不报完整，恢复与已完成清单重放 | test_works |
| A14 | 真实空用户列表与认证错误区分 | test_works、test_content |
| A15 | 单批成功/404失败/重复输入，保留成功与恢复失败项 | test_download |
| A16 | 相同作品复用有效文件，高质量恢复不被旧低质缓存掩盖 | test_download；真实repeat记录 |
| A17 | 标题非身份，独立目标目录有效；被改文件保留另修 | test_download |
| A18 | 8页仅7页成功，补下只请求缺页，原文件hash/mtime不变 | test_acceptance_edges.test_eight_page_404_resume_fetches_only_missing_page_without_rewriting_sources |
| A19 | 已完成文件删除可补下，人工改动不覆盖 | test_download；真实live-repair记录 |
| A20 | 2MiB非空断点、正常206、服务器忽略Range、416、错误范围、ETag变化；SIGINT130及恢复 | test_download、test_acceptance_edges |
| A21 | 两进程同媒体写入互斥，一个下载一个复用 | test_download.test_parallel_jobs_share_one_valid_media |
| A22 | 三张可辨识静态图9秒，页内无新增运动 | test_gallery |
| A23 | 短配乐循环、长配乐裁切、末尾非静音、参数变化复用素材 | test_gallery、test_acceptance_edges |
| A24 | 横竖图与四边标记、黑补边、等比不裁、非方形像素显示比例 | test_acceptance_edges、test_gallery |
| A25 | 视频动态页、GIF自身动作与后续静态页；无配乐时原声/静音 | test_gallery，真实8页7动态样本 |
| A26 | 有明确整篇源候选则不转码直接保存，源字节摘要一致 | test_gallery；真实图集整篇源视频样本未找到，明确受阻 |
| A27 | 缺页或声明配乐失败不完成，保留已成功素材 | test_gallery、test_acceptance_edges |
| A28 | 一级/回复跨页、数量完成与源穷尽区分、预算或异常失败 | test_comments；真实一级2页通过，真实回复受阻 |
| A29 | 三模式、广告上下文、纯表情、精确短句、跨页乱序刷屏窗口、负评保留 | test_comments |
| A30 | 全过滤仍可解释，父被过滤不删除有效回复 | test_comments |
| A31 | 同输入同规则确定重洗、原始hash不变、不触网 | test_comments |
| A32 | 旧消息可搜索导出、重复抓取不重复保存 | test_chat、原verify；真实历史/search/export |
| A33 | 历史预算partial、中途故障保留快照、监听中断与登录墙 | test_chat；真实5轮空闲监听通过，新增事件分支无样本 |
| A34 | stdout单个JSON、子进程协议/异常/退出码、诊断隔离 | test_runtime、原test_regressions |
| A35 | 批量失败回执存在、错误定位、已完成素材可恢复 | test_download、test_works、test_comments、test_chat |
| A36 | 清单越界、符号链接、无协议代理泄密、非官方跳转、跨profile/跨账号回退拒绝，生产hash不变 | test_installer_runtime、test_content、test_runtime，protected-baseline对比 |

## 未冒充已验证的边界

- Windows 原生运行、干净机器的联网依赖安装没有实际设备级验证；隔离安装器和受控依赖失败/回滚有测试
- 独立 install.sh 文件级符号链接不是 Skill 目录链接约定，未支持该额外方式；安装先从实际 SKILL.md 解析路径
- 平台真实回复接口、真实图集整篇源视频候选和监听新事件见 live-summary.json 的受阻记录
- 真实业务样本、认证与群消息仅在已忽略的 live-validation 目录，本表不包含凭据或消息内容
