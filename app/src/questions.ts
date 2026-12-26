import { useLoad } from '@/session';
import type { ReviewItem } from '@/types';

/** Questions with the same name get one card, so nobody answers four times. */
export function group(items: ReviewItem[]): ReviewItem[][] {
  const groups = new Map<string, ReviewItem[]>();
  for (const item of items) {
    const { transaction: txn, candidates, remember } = item;
    const side = Number(txn.amount) < 0 ? 'out' : 'in';
    const key = candidates.length || !remember ? `one ${txn.id}` : `${side} ${txn.merchant}`;
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return [...groups.values()];
}

export function useQuestions() {
  const { data, error, retry } = useLoad<ReviewItem[]>('/review');
  return { questions: data ? group(data) : null, error, retry };
}
