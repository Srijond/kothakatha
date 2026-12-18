export type Lang = "bn" | "en";
export type Role = "OWNER" | "MANAGER" | "GODOWN_KEEPER" | "SUPER_ADMIN";
export interface Staff { id: string; full_name: string; phone_e164: string; email: string | null; role: Role; preferred_language: Lang; is_active: boolean }
export interface Me extends Staff { tenant: { id: string; name: string; name_bn: string; approval_threshold_bdt: string; default_bag_weight_lbs: string } | null; whatsapp_mode: string; voice_ready: boolean }
export interface Customer { id: string; code: string; name: string; name_bn: string; phone_e164: string | null; company_name: string; area: string; credit_limit: string;
  default_payment_terms_days: number; is_active: boolean; notes: string; opening: string; total_sales: string; total_received: string; remaining: string; overdue: string;
  oldest_due: string | null; last_payment: string | null }
export interface Product { id: string; brand: string; yarn_spec: string; label: string; weight_per_unit_lbs: string; current_stock_units: string; low_stock_units: string;
  default_rate_per_lb?: string; is_active: boolean; low: boolean }
export interface Tx { id: string; voucher_no: string | null; type: string; status: string; source: string; customer_id: string | null; customer_name: string | null; customer_name_bn: string | null;
  product: string | null; qty_units: string | null; weight_lbs: string | null; rate_per_lb: string | null; gross_amount: string; paid_now_amount: string; due_amount: string;
  payment_method: string | null; entry_date: string; due_date: string | null; raw_input_text: string | null; created_by_name: string | null; created_at: string; notes: string }
