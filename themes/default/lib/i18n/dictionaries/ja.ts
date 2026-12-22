import type { Dictionary } from './en';

const ja: Dictionary = {
  skipLink: 'コンテンツへスキップ',

  site: {
    metaDescription: 'Next.jsによるモダンなヘッドレスCMS',
  },

  comments: {
    title: 'コメント',
    name: 'お名前',
    body: 'コメント本文',
    submit: '確認のために送信',
    review: 'コメントは承認後に表示されます。',
    sent: 'ありがとうございます。コメントは承認待ちです。',
    error: '送信できませんでした。もう一度お試しください。',
    more: 'コメントをもっと見る',
  },
  nav: {
    ariaMain: 'メインナビゲーション',
    blog: 'ブログ',
    about: '概要',
    menu: 'メニュー',
    closeMenu: 'メニューを閉じる',
  },

  header: {
    preferencesError: '設定を保存できませんでした。',
    searchPlaceholder: '検索…',
    searchAriaLabel: '検索',
    language: '言語',
  },

  themeToggle: {
    toggle: 'カラーテーマを切り替える',
    toLight: 'ライトテーマに切り替える',
    toDark: 'ダークテーマに切り替える',
  },

  footer: {
    description:
      'モダンなヘッドレスCMS：コンテンツは管理パネルで管理され、Next.jsのサーバーサイドレンダリングでここに表示されます。',
    navigate: 'ナビゲーション',
    ariaLabel: 'フッター',
    blog: 'ブログ',
    about: '概要',
    search: '検索',
    ariaSocial: 'ソーシャルメディア',
    social: 'ソーシャル',
    copyright: '© {year} MDHAPS CMS. すべての権利を保有します。',
  },

  home: {
    badge: 'モダンなヘッドレスCMS',
    titlePrefix: '',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: 'へようこそ',
    tagline: 'コンテンツの作成と管理を簡単に — 読者には速く、編集者には快適に',
    viewBlog: 'ブログを見る',
    adminPanel: '管理パネル',
    latestPosts: '最新の投稿',
    latestPostsSub: 'ブログの新着記事',
    viewAllPosts: 'すべての投稿を見る',
    featuresTitle: '特徴',
    featuresSub: 'モダンなCMSに期待するすべて',
    features: [
      {
        title: '高速',
        text: 'Next.js App Routerによるサーバーサイドレンダリングで最適なパフォーマンスを実現',
      },
      {
        title: '拡張可能',
        text: 'カスタム機能を追加できるプラグインシステム',
      },
      {
        title: 'テーマ対応',
        text: 'カスタムテーマを作成するか、デフォルトテーマを使用',
      },
    ],
  },

  blog: {
    title: 'ブログ',
    subtitle: '最新の記事とお知らせ',
    metaTitle: 'ブログ',
    metaDescription: '最新の記事とお知らせ',
    postsTagged: 'タグが付いた投稿',
    clear: 'クリア',
    clearTagAria: 'タグフィルターをクリア',
    errorTitle: 'コンテンツは一時的に利用できません',
    errorText: 'しばらくしてからもう一度お試しください。',
    tryAgain: '再試行',
    goHome: 'ホームへ戻る',
    emptyTagTitle: 'タグ「{tag}」の投稿はまだありません',
    emptyTagText: '別のタグを試すか、すべての投稿をご覧ください。',
    viewAllPosts: 'すべての投稿を見る',
    emptyTitle: '投稿はまだありません',
    emptyText: 'ブログは現在空です。管理パネルで最初の投稿を公開すると、ここに表示されます。',
    goToAdmin: '管理パネルへ',
  },

  pagination: {
    ariaLabel: 'ページネーション',
    pageOf: '{pages}ページ中{page}ページ目',
    previous: '前へ',
    next: '次へ',
    prevAria: '前のページへ',
    nextAria: '次のページへ',
    pageAria: '{page}ページ目',
    pageCurrentAria: '{page}ページ目（現在のページ）',
  },

  post: {
    backToBlog: 'ブログに戻る',
    minRead: '約{minutes}分で読めます',
    previousPost: '前の投稿',
    nextPost: '次の投稿',
    morePosts: 'その他の投稿',
    relatedPosts: '関連記事',
  },

  postCard: {
    anonymous: '匿名',
    noExcerpt: '抜粋はありません',
    draft: '下書き',
  },

  preview: {
    unsupported: 'このテーマではこのブロックを表示できません',
    badge: 'プレビュー',
    title: 'コンテンツのプレビュー',
    notice:
      '最後に保存されたバージョンを表示しています。このページはインデックスされず、プレビューリンクでのみ表示できます。',
  },

  search: {
    metaTitle: '検索',
    title: '検索',
    subtitle: 'タイトルや内容から投稿を探す',
    placeholder: '投稿を検索…',
    inputAriaLabel: '投稿を検索',
    button: '検索',
    unavailable: '現在検索は利用できません。後でもう一度お試しください。',
    failed: '検索に失敗しました。後でもう一度お試しください。',
    persistPre: '問題が解決しない場合は、',
    persistLink: 'ブログ',
    persistPost: 'をご覧ください。',
    hint: '上にキーワードを入力してEnterキーを押してください — タイトル、抜粋、本文から投稿を検索します。',
    recentPosts: '最近の投稿',
    nothingFound: '「{query}」に一致するものは見つかりませんでした',
    found: '検索結果：{total}件',
    noMatchTitle: 'この検索に一致する投稿はありません。試してみてください：',
    tipShorter: 'より短い、または一般的な単語',
    tipSpelling: 'スペルの確認',
    tipSynonyms: '同義語 — 検索は単語全体に一致します',
  },

  about: {
    metaTitle: '概要',
    metaDescription: 'このサイトと、それを動かしているMDHAPS CMSについて',
    title: '概要',
    subtitle: 'このサイトについてのご紹介',
    introPre: 'このサイトは ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' で動いています — モダンなヘッドレスコンテンツ管理システムです。コンテンツは管理パネルで管理され、Next.jsのサーバーサイドレンダリングでここに表示されるため、ページの読み込みが速く、SEOにも優れています。',
    findTitle: 'ここで見つかるもの',
    findPre: '',
    findLink: 'ブログ',
    findPost:
      'では最新の記事やお知らせを集めています。ヘッダーの検索を使えば、タイトルや内容から投稿をすばやく見つけられます。',
    techTitle: '技術',
    tech1: 'コンテンツタイプ、メディア、公開ワークフローを備えたヘッドレスAPI',
    tech2: '増分静的再生成を備えたサーバーレンダリングテーマ',
    tech3: '全文検索とプラグイン拡張',
    outroPre: 'このページをあなた自身のストーリーに置き換えてください：テーマ内の',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'を編集するか、管理パネルでコンテンツを管理します。',
  },

  notFound: {
    title: 'ページが見つかりません',
    text: 'お探しのページは存在しないか、移動されました。',
    backHome: 'ホームへ戻る',
  },

  error: {
    title: '問題が発生しました',
    text: 'ページを読み込めませんでした。多くの場合これは一時的なもので — サーバーへの接続時の小さな問題です — 再試行すると解決することがほとんどです。',
    reference: 'エラー参照：',
    tryAgain: '再試行',
    goHome: 'ホームへ戻る',
  },
};

export default ja;
