export type Kind = 'chequing' | 'savings' | 'credit_card';
export type Bank = 'bmo' | 'cibc' | 'td' | 'rbc' | 'scotiabank' | 'amex' | 'other';
export type Flow = 'spending' | 'refund' | 'income' | 'moved' | 'pending';

export type Account = {
  id: number;
  name: string;
  kind: Kind;
  currency: string;
  bank: Bank | null;
  transaction_count: number;
  latest: string | null;
};

export type Goal = {
  id: number;
  name: string;
  target: string;
  target_date: string | null;
  account_id: number | null;
  account_name: string | null;
  currency: string;
  saved: string;
};

export type Txn = {
  id: number;
  account_id: number;
  account_name: string;
  account_kind: Kind;
  currency: string;
  posted_on: string;
  name: string;
  merchant: string;
  amount: string;
  category: string;
  flow: Flow;
  treat_as: 'counted' | 'moved' | null;
  pair_id: number | null;
  pair_account: string | null;
};

export type TxnPage = { items: Txn[]; total: number };
export type ReviewItem = { transaction: Txn; candidates: Txn[]; similar: number; remember: boolean };

export type Match = { outflow: Txn; inflow: Txn; days_apart: number; reason: 'you' | 'wording' | 'route' };
export type Rule = { id: number; merchant: string; category: string | null; treat_as: 'counted' | 'moved' | null };

export type Summary = {
  month: string | null;
  months: string[];
  currency: string;
  currencies: string[];
  all_out: string;
  moved: string;
  elsewhere: string;
  waiting: string;
  refunds: string;
  spent: string;
  income: string;
  categories: { category: string; amount: string }[];
  comparison: { month: string; spent: string; through_day: number | null } | null;
  trend: { month: string; spent: string }[];
  review_count: number;
};

export type Recurring = {
  merchant: string;
  currency: string;
  rhythm: 'monthly' | 'yearly';
  amount: string;
  previous_amount: string | null;
  last_charged: string;
  next_expected: string;
};

export type ImportResult = {
  import_id: number;
  rows_in_file: number;
  rows_added: number;
  duplicates_skipped: number;
  needs_review: number;
  matched: number;
  matched_amount: string;
};

export type ImportHistory = {
  id: number;
  account_id: number;
  filename: string;
  rows_in_file: number;
  rows_added: number;
  created_at: string;
};
