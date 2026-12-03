# GitHub Release とデモの運用

`main` に push すると、GitHub Actions の **Update distribution and publish** がビルドとテストを実行する。テストが通り、生成物に差分があれば、Actions が `dist/` の JavaScript と `src/` の生成済みパーサーを `main` にコミットする。

GitHub Pages は、生成物を含むコミットを Jekyll でビルドしてデモを配信する。Pages の公開元には **GitHub Actions** を指定する。

前回の正式リリースから `dist/` が変わった場合、同じコミットに既存の最大バージョンからパッチ番号を1つ上げたタグを付ける。Release には変更履歴と `chord2mml.js`、`chord2mml.mjs` を添付する。GitHub が用意するソース ZIP にも同じビルド結果が入る。

再実行するには GitHub の **Actions → Update distribution and publish → Run workflow** で `main` を選ぶ。
