import type { ImageSourcePropType } from 'react-native';

import type { Bank, Kind } from '@/types';

type Info = { name: string; short: string; hint: string };

export const BANKS: Record<Bank, Info> = {
  bmo: { name: 'BMO', short: 'BMO', hint: 'On BMO’s website, open the account and download its transactions as CSV.' },
  cibc: { name: 'CIBC', short: 'CIBC', hint: 'On CIBC’s website, open the account and download its transactions as CSV.' },
  td: { name: 'TD', short: 'TD', hint: 'In EasyWeb, open the account and pick Spreadsheet (.CSV) beside Download, at the bottom.' },
  rbc: { name: 'RBC', short: 'RBC', hint: 'On RBC’s website, download transactions as CSV. Pick one account, not all of them.' },
  scotiabank: { name: 'Scotiabank', short: 'Scotia', hint: 'On Scotiabank’s website, open the account and download it as CSV. Pending ones are skipped.' },
  amex: { name: 'Amex', short: 'Amex', hint: 'On the Amex website, open Statements & Activity, press Download and pick CSV, not Excel.' },
  other: {
    name: 'Other',
    short: '',
    hint: 'Needs three columns: Date (2026-12-31), Description and Amount, with money out as a negative number.',
  },
};

export const BANK_ORDER = Object.keys(BANKS) as Bank[];

/**
 * Official logos go here once you have the bank's permission to use them. Save
 * the file in assets/banks and add a line such as:
 *   td: require('../assets/banks/td.png'),
 * Any bank without one shows its short name instead.
 */
export const BANK_LOGOS: Partial<Record<Bank, ImageSourcePropType>> = {};

export function formatFor(bank: Bank, kind: Kind): string {
  if (bank === 'bmo') return kind === 'credit_card' ? 'bmo_credit_card' : 'bmo_bank_account';
  return bank === 'other' ? 'simple' : bank;
}
