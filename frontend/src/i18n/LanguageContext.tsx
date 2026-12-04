import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { dictionaries, type Lang } from "./translations";

type Ctx = { lang: Lang; setLang: (l: Lang) => void; t: (k: string) => string };

const LanguageContext = createContext<Ctx>({ lang: "es", setLang: () => {}, t: (k) => k });

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => localStorage.getItem("agielshield_lang") === "pt" ? "pt" : "es");
  useEffect(() => {
    document.documentElement.lang = lang;
    localStorage.setItem("agielshield_lang", lang);
  }, [lang]);
  const t = useMemo(() => (k: string) => dictionaries[lang][k] ?? dictionaries.es[k] ?? k, [lang]);
  return <LanguageContext.Provider value={{ lang, setLang, t }}>{children}</LanguageContext.Provider>;
}

export const useI18n = () => useContext(LanguageContext);