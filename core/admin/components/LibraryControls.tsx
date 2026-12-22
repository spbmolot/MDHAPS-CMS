import { ChevronLeft, ChevronRight, Search, SearchX, X } from 'lucide-react';
import { useI18n, type LocaleCode } from '@/lib/i18n';
import { btnSmSecondary, inputSmClass } from '@/components/ui';

// This search only covers the current API page. The status/type controls filter the full collection.
const copy: Record<LocaleCode, { search: string; empty: string; drop: string }> = {
  en: {
    search: 'Search this page',
    empty: 'No matches on this page',
    drop: 'Drop files to upload',
  },
  ru: {
    search: 'Поиск на странице',
    empty: 'На этой странице ничего не найдено',
    drop: 'Перетащите файлы для загрузки',
  },
  de: {
    search: 'Auf dieser Seite suchen',
    empty: 'Keine Treffer auf dieser Seite',
    drop: 'Dateien zum Hochladen ablegen',
  },
  es: {
    search: 'Buscar en esta página',
    empty: 'Sin resultados en esta página',
    drop: 'Suelta los archivos para subirlos',
  },
  fr: {
    search: 'Rechercher sur cette page',
    empty: 'Aucun résultat sur cette page',
    drop: 'Déposez des fichiers à importer',
  },
  pt: {
    search: 'Buscar nesta página',
    empty: 'Nenhum resultado nesta página',
    drop: 'Solte os arquivos para enviar',
  },
  ar: {
    search: 'بحث في هذه الصفحة',
    empty: 'لا توجد نتائج في هذه الصفحة',
    drop: 'أفلت الملفات للرفع',
  },
  zh: { search: '在此页搜索', empty: '本页没有匹配项', drop: '拖放文件以上传' },
  ja: {
    search: 'このページ内を検索',
    empty: 'このページに一致する項目はありません',
    drop: 'ファイルをドロップしてアップロード',
  },
  hi: {
    search: 'इस पेज पर खोजें',
    empty: 'इस पेज पर कोई मिलान नहीं मिला',
    drop: 'अपलोड करने के लिए फ़ाइलें छोड़ें',
  },
};

export function useLibraryLabels() {
  return copy[useI18n().locale];
}

export function PageSearch({
  query,
  onChange,
  label,
  disabled,
}: {
  query: string;
  onChange: (value: string) => void;
  label?: string;
  disabled?: boolean;
}) {
  const labels = useLibraryLabels();
  const { t } = useI18n();
  return (
    <div className="relative w-full min-w-0 sm:min-w-56 sm:max-w-72 sm:flex-1">
      <Search
        aria-hidden
        className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
      />
      <input
        type="search"
        value={query}
        disabled={disabled}
        aria-label={label || labels.search}
        placeholder={label || labels.search}
        className={`${inputSmClass} !ps-9 ${query ? '!pe-9' : ''} [&::-webkit-search-cancel-button]:appearance-none`}
        onChange={(event) => onChange(event.target.value)}
      />
      {query && (
        <button
          type="button"
          disabled={disabled}
          className="absolute end-1 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
          aria-label={t('common.close')}
          onClick={() => onChange('')}
        >
          <X aria-hidden className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

export function NoResults({ label }: { label?: string } = {}) {
  const labels = useLibraryLabels();
  return (
    <div
      role="status"
      className="flex flex-col items-center gap-3 py-14 text-center text-sm text-muted"
    >
      <SearchX aria-hidden className="h-7 w-7" />
      {label || labels.empty}
    </div>
  );
}

export function Pager({
  page,
  pages,
  setPage,
}: {
  page: number;
  pages: number;
  setPage: (page: number) => void;
}) {
  const { t } = useI18n();
  if (pages <= 1) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-3 sm:px-6">
      <button
        type="button"
        onClick={() => setPage(page - 1)}
        disabled={page === 1}
        className={btnSmSecondary}
        aria-label={t('common.previous')}
      >
        <ChevronLeft aria-hidden size={16} className="rtl:rotate-180" />
        <span className="hidden sm:inline">{t('common.previous')}</span>
      </button>
      <span className="text-sm tabular-nums text-muted" aria-live="polite">
        {t('common.pageOf', { page, total: pages })}
      </span>
      <button
        type="button"
        onClick={() => setPage(page + 1)}
        disabled={page >= pages}
        className={btnSmSecondary}
        aria-label={t('common.next')}
      >
        <span className="hidden sm:inline">{t('common.next')}</span>
        <ChevronRight aria-hidden size={16} className="rtl:rotate-180" />
      </button>
    </div>
  );
}

export const libraryTab =
  'inline-flex items-center justify-center gap-2 border-b-2 px-1 py-3.5 text-sm font-medium transition-colors';
export const selectedTab = 'border-primary text-primary';
export const idleTab =
  'border-transparent text-muted hover:text-foreground hover:border-border-strong';
export const totalLabel =
  'inline-flex rounded-lg bg-primary/10 px-2.5 py-1 text-sm font-semibold tabular-nums text-primary';
