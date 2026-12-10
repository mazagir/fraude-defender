export type RiskLevel = 'critical' | 'alto' | 'medio' | 'bajo';

export type Severity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export type ScanType = 'url' | 'whatsapp' | 'mensaje' | 'message' | 'correo' | 'email' | 'qr';

export interface DomainVerdict {
  es_real: boolean | null;
  confianza: number | null;
  marca_imita: string | null;
  dominio_oficial: string | null;
  razones: string[];
  score: number | null;
}

export interface IntegrationProviderResult {
  provider: string;
  label: string;
  status: 'ok' | 'not_configured' | 'error' | string;
  malicious: boolean | null;
  risk_score: number;
  detections: number;
  summary: string;
  details?: Record<string, unknown>;
}

export interface IntegrationsResult {
  url: string;
  host: string | null;
  status: string;
  verdict: 'malicious' | 'unknown' | 'unavailable' | string;
  risk_score: number;
  level: Severity;
  summary: string;
  providers: IntegrationProviderResult[];
  configured_count: number;
  degraded: boolean;
  cached?: boolean;
}

export interface MLPrediction {
  probabilidad: number;
  nivel: Severity;
  entrenado: boolean;
  metodo: string;
  modelo_version: string | null;
  motivo?: string | null;
}

export interface ScanResult {
  score: number;
  level: Severity;
  explanation: string;
  recommendations: string[];
  indicators: string[];
  posible_fraude?: boolean;
  tipo_fraude_probable?: string | null;
  veredicto_dominio?: DomainVerdict | null;
  integraciones?: IntegrationsResult | null;
  modelo_ml?: MLPrediction | null;
}

export interface UserData {
  email: string;
  nombre: string;
  rol: string;
}

export interface FraudReport {
  id: number;
  phone_number?: string | null;
  bank_account?: string | null;
  domain?: string | null;
  description: string;
  risk_level: string;
  risk_score: number;
  malicious_indicators?: string | null;
  status?: 'pending' | 'verified' | 'rejected';
  source?: string;
  report_count?: number;
  verified_at?: string | null;
  created_at: string;
  user_id?: number | null;
}

export interface ScanHistoryEntry {
  id: number;
  tipo: string;
  contenido: string;
  score: number;
  nivel_riesgo: string;
  creado_en: string;
}

export interface ThreatIntel {
  total_threats: number;
  active_iocs: number;
  countries_monitored: number;
  top_threats: { tipo: string; count: number }[];
  recent_events: ThreatEvent[];
}

export interface ThreatEvent {
  id?: string;
  tipo: string;
  severidad: string;
  origen: string;
  pais: string;
  timestamp: string;
  indicador: string;
  score: number;
  descripcion?: string;
}

export interface TelemetryEvent {
  id?: string;
  type: string;
  severity: string;
  source: string;
  payload?: Record<string, unknown>;
  timestamp: string;
}

export interface TelemetryMetrics {
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export interface GamificationState {
  reputation: number;
  badges: string[];
  level?: string;
  streak?: number;
  last_scan_date?: string;
}

export interface LoginResponse {
  access_token: string;
  token?: string;
  usuario?: {
    email: string;
    nombre: string;
    rol: string;
  };
}

export interface MessageState {
  tipo: 'ok' | 'error';
  texto: string;
}

export interface SimulatedLog {
  id: number;
  time: string;
  type: string;
  text: string;
}

export interface ReportForm {
  phone_number?: string;
  bank_account?: string;
  domain?: string;
  description?: string;
  risk_level?: string;
}


