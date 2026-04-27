# Git 历史说明

这个仓库由对话过程中生成的多个版本整理而来。每个关键 ZIP 版本被整理为一个 Git commit，最终代码停留在 `0.5.4-final-polish`。

## 提交历史

```text
28373a2 chore: initial NapCat Hermes bridge scaffold
72f35f9 feat: add layered ping diagnostics
4f2558b fix: support Hermes default profile
96c8db1 feat: add media upload and artifact sending
446dead docs: expand setup and architecture documentation
9efdaed feat: add env hot reload support
d9b72ce chore: polish stability and maintenance docs
490947b fix: apply stability fixes before WSL release
f0cdce2 chore: finalize WSL all-in-one release
584ae8e fix: decouple OneBot lifecycle from Hermes gateway
7b92f53 fix: use Hermes gateway stop and run replace
1b05a47 chore: final syntax and packaging checks
ee32ece feat: add model command foundation
b29f9da feat: support Hermes-style model syntax
6ad5bba feat: enhance status diagnostics
f4dd8d9 chore: slim status output
f35f599 docs: final polish and release checklist
```

## 最终版本重点

```text
1. WSL all-in-one：NapCat / Hermes / bridge 都在 WSL 运行
2. Hermes gateway 与 OneBot WebSocket 生命周期解耦
3. profile 切换使用 gateway stop + gateway run --replace
4. /model 支持 Hermes 风格模型切换语法
5. /status 返回精简系统状态
6. 非管理员管理命令会作为普通对话处理
7. 支持用户上传图片/文件和 artifact 返回
8. 打包排除 .env、logs、缓存和运行数据
```

## 推送到 GitHub

```bash
git remote add origin git@github.com:<your-name>/<repo-name>.git
git branch -M main
git push -u origin main
```
