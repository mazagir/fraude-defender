import { useState } from "react";
import { motion } from "framer-motion";
import { FaShieldAlt, FaLink, FaWhatsapp, FaEnvelope, FaQrcode, FaComment, FaArrowRight } from "react-icons/fa";
import { useI18n } from "../../i18n/LanguageContext";

interface OnboardingProps {
  onFinish: (preferredScan: string, simpleMode: boolean) => void;
}

const options = [
  { id: "url", label: "Un enlace", icon: <FaLink /> },
  { id: "whatsapp", label: "Un mensaje de WhatsApp", icon: <FaWhatsapp /> },
  { id: "message", label: "Un SMS o texto", icon: <FaComment /> },
  { id: "email", label: "Un correo", icon: <FaEnvelope /> },
  { id: "qr", label: "Un código QR", icon: <FaQrcode /> },
];

export default function Onboarding({ onFinish }: OnboardingProps) {
  const { t } = useI18n();
  const [step, setStep] = useState(0);
  const [preferredScan, setPreferredScan] = useState("url");
  const [simpleMode, setSimpleMode] = useState(true);

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-[60] flex items-center justify-center p-4 font-sans" role="dialog" aria-modal="true" aria-label="Bienvenida a AgielShield">
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-lg bg-[#070911] border border-slate-800 rounded-2xl p-7 shadow-2xl space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-cyan-400 flex items-center justify-center text-slate-950"><FaShieldAlt /></div>
          <div>
            <h2 className="text-lg font-bold text-slate-100">{t("onb.welcome")}</h2>
            <p className="text-[11px] text-slate-400 font-mono">Paso {step + 1} de 3</p>
          </div>
        </div>

        {step === 0 && (
          <div className="space-y-3 text-sm text-slate-300">
            <p>{t("onb.intro1")}</p>
            <p className="text-xs text-slate-400">Pega aquello que te genera duda. Nunca compartas contraseñas ni códigos de verificación.</p>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-3">
            <p className="text-sm text-slate-300">{t("onb.question")}</p>
            <div className="grid grid-cols-2 gap-2">
              {options.map((o) => (
                <button key={o.id} type="button" onClick={() => setPreferredScan(o.id)} className={`flex items-center gap-2 rounded-xl border px-3 py-3 text-xs font-semibold transition-colors cursor-pointer ${preferredScan === o.id ? "border-cyan-400/60 bg-cyan-500/10 text-cyan-300" : "border-slate-800 text-slate-400 hover:border-slate-700"}`}>
                  {o.icon} {o.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-3">
            <p className="text-sm text-slate-300">{t("onb.resultQ")}</p>
            <label className="flex items-start gap-3 rounded-xl border border-slate-800 p-4 cursor-pointer">
              <input type="checkbox" checked={simpleMode} onChange={(e) => setSimpleMode(e.target.checked)} className="mt-0.5 accent-cyan-500" />
              <span>
                <span className="block text-xs font-bold text-slate-200">{t("onb.simple")}</span>
                <span className="block text-[11px] text-slate-400 mt-1">{t("onb.simpleDesc")}</span>
              </span>
            </label>
          </div>
        )}

        <div className="flex items-center justify-between pt-2 border-t border-slate-900">
          <button type="button" aria-label="Paso anterior" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0} className="text-xs text-slate-400 hover:text-slate-300 disabled:opacity-30 cursor-pointer">{t("onb.back")}</button>
          <button type="button" onClick={() => { if (step < 2) setStep(step + 1); else onFinish(preferredScan, simpleMode); }} className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 text-slate-950 font-bold text-xs px-5 py-2.5 cursor-pointer">
            {step < 2 ? t("onb.next") : t("onb.start")} <FaArrowRight />
          </button>
        </div>
      </motion.div>
    </div>
  );
}