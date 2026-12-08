export type Language = 'en' | 'zh-CN';

export const languageKey = 'urms.language';

type Messages = Record<string, string>;
type Catalogs = Record<Language, Messages>;

export type Translate = (message: string, values?: Record<string, string | number>) => string;

async function loadCatalog(language: Language): Promise<Messages> {
  try {
    const response = await fetch(`${import.meta.env.BASE_URL}locales/${language}.json`, {cache: 'no-cache'});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);

    const data: unknown = await response.json();
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      throw new Error('Expected a JSON object');
    }

    return Object.fromEntries(Object.entries(data).filter(([, value]) => typeof value === 'string'));
  } catch (error) {
    console.warn(`Could not load Studio language file: ${language}`, error);
    return {};
  }
}

export async function loadCatalogs(): Promise<Catalogs> {
  const [en, chinese] = await Promise.all([loadCatalog('en'), loadCatalog('zh-CN')]);
  return {en, 'zh-CN': chinese};
}

export function translate(catalogs: Catalogs, language: Language): Translate {
  return (message, values) => {
    const selected = catalogs[language];
    const label = Object.hasOwn(selected, message) ? selected[message]
      : Object.hasOwn(catalogs.en, message) ? catalogs.en[message] : message;
    return values ? label.replace(/\{(\w+)\}/g, (token, key) => String(values[key] ?? token)) : label;
  };
}

export function initialLanguage(): Language {
  try {
    return window.localStorage.getItem(languageKey) === 'zh-CN' ? 'zh-CN' : 'en';
  } catch {
    return 'en';
  }
}
