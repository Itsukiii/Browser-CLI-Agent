# 协作任务 HANDOFF 目录

每项可独立交付的开发任务或PR，创建 `YYYY-MM-DD_<short-topic>_HANDOFF.md`。同一PR的后续提交更新同一份HANDOFF。详情与示例格式请阅读上级 [README](../README.md) 和 [HANDOFF_TEMPLATE](../HANDOFF_TEMPLATE.md)。

这个目录内的HANDOFF文件随着各自开发分支提交；PR尚未合并时，从**该PR当前head分支**读取，合并后可从`lite`查看。对方可以在PR评论中反馈，并在自己的HANDOFF记录消费了哪个PR/SHA。

目录中的各个HANDOFF文件不预设具体负责人，由实际变更的Codex维护。详细的正式阶段HANDOFF可通过本目录短索引链接到`docs/lite/`已有文件。

查看已合并记录：

~~~powershell
git log --date=short --pretty=format:"%h %ad %s" -- docs/lite/collab/handoffs
~~~
