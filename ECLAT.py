import pandas as pd
import math
from itertools import combinations
from pathlib import Path

# data preparation

def read_transactions(file_path):
    df = pd.read_excel(file_path)
    df.columns = df.columns.astype(str).str.strip().str.lower()
    if list(df.columns).count("tid") != 1:
        raise ValueError("Excel must contain exactly one tid column")
    if list(df.columns).count("items") != 1:
        raise ValueError("Excel must contain exactly one items column")
    transactions = []
    used_ids = set()
    for tid, row in zip(df["tid"], df["items"]):
        if pd.isna(tid):
            raise ValueError("Missing Transaction ID")
        if tid in used_ids:
            raise ValueError("Duplicate Transaction ID")
        used_ids.add(tid)
        if pd.isna(row):
            continue
        transaction = [
            item.strip()
            for item in str(row).split(",")
            if item.strip()
        ]
        transaction = list(dict.fromkeys(transaction))
        if transaction:
            transactions.append((tid, transaction))
    if not transactions:
        raise ValueError("No valid transactions found")
    return transactions


def convert_to_vertical(transactions):
    vertical = {}
    for tid, transaction in transactions:
        for item in transaction:
            if item not in vertical:
                vertical[item] = set()
            vertical[item].add(tid)
    return vertical


# ECLAT

def convert_min_support(min_support, n_transactions):
    if n_transactions <= 0 or not math.isfinite(min_support) or min_support <= 0:
        raise ValueError('Support and transaction count must be positive')
    if min_support <= 1:
        count = math.ceil(round(min_support * n_transactions, 9))
    else:
        if min_support != int(min_support):
            raise ValueError('Support count must be an integer')
        count = int(min_support)
    return max(1, count)


def freq_1_itemset(vertical_data, min_support):
    L1 = {}
    freq_items = []
    for item, transaction_id in sorted(vertical_data.items()):
        support = len(transaction_id)
        if support >= min_support:
            items = (item,)
            L1[items] = support
            freq_items.append((items, transaction_id))
    return L1, freq_items


def more_freq_itemsets(freq_items, min_support):
    current_level = {}
    new_freq_items = []
    for i in range(len(freq_items)):
        current_item, current_transaction_id = freq_items[i]
        for j in range(i + 1, len(freq_items)):
            next_item, next_transaction_id = freq_items[j]
            if current_item[:-1] != next_item[:-1]:
                break
            common = current_transaction_id & next_transaction_id
            support = len(common)
            if support >= min_support:
                new_items = current_item + (next_item[-1],)
                current_level[new_items] = support
                new_freq_items.append((new_items, common))
    if not new_freq_items:
        return []
    return [current_level] + more_freq_itemsets(new_freq_items, min_support)


def eclat(vertical_data, min_support):
    L1, freq_items = freq_1_itemset(vertical_data, min_support)
    if not L1:
        return {}, []
    levels = [L1] + more_freq_itemsets(freq_items, min_support)
    all_frequent_itemsets = {}
    for level in levels:
        all_frequent_itemsets.update(level)
    return all_frequent_itemsets, levels


# association rules and lift

def generatingAssociationRules(frequentItemsets, numberOfTransactions):
    rules = []
    for itemset, count in frequentItemsets.items():
        if len(itemset) < 2:
            continue
        for size in range(1, len(itemset)):
            for left in combinations(itemset, size):
                right = tuple(i for i in itemset if i not in left)
                support = count / numberOfTransactions
                confidence = count / frequentItemsets[left]
                rules.append({'antecedent': left, 'consequent': right,
                              'support': support, 'confidence': confidence})
    return rules


def calculatingLift(rules, frequentItemsets, numberOfTransactions):
    for rule in rules:
        rightSupport = frequentItemsets[rule['consequent']] / numberOfTransactions
        rule['lift'] = rule['confidence'] / rightSupport
    return rules


# strong rules and experiments

def filter_strong_rules(rules, min_confidence):
    if not 0 <= min_confidence <= 1:
        raise ValueError('Confidence must be between 0 and 1')
    strong = []
    for rule in rules:
        if rule['confidence'] >= min_confidence:
            strong.append(rule)
    strong.sort(key=lambda r: (r['confidence'], r['lift']), reverse=True)
    return strong


def run_experiments(transactions, support_values, confidence_values):
    results = []
    n = len(transactions)
    if not n:
        raise ValueError('No transactions')
    vertical = convert_to_vertical(transactions)
    for min_sup in support_values:
        min_count = convert_min_support(min_sup, n)
        frequent, levels = eclat(vertical, min_count)
        all_rules = generatingAssociationRules(frequent, n)
        all_rules = calculatingLift(all_rules, frequent, n)
        for min_conf in confidence_values:
            strong = filter_strong_rules(all_rules, min_conf)
            results.append({
                'min_support': min_sup,
                'min_count': min_count,
                'min_confidence': min_conf,
                'itemsets': len(frequent),
                'all_rules': len(all_rules),
                'strong_rules': len(strong),
                'rules': strong,
                'levels': levels,
                'association_rules': all_rules,
                'n_transactions': n })
    return results


def show_rule(rule):
    a = ', '.join(sorted(rule['antecedent']))
    c = ', '.join(sorted(rule['consequent']))
    return (f'{{{a}}} -> {{{c}}}   sup={rule["support"]:.2f}  '
            f'conf={rule["confidence"]:.2f}  lift={rule["lift"]:.2f}')


def print_comparison_table(results):
    print('\nCOMPARISON BETWEEN RUNS')
    print(f'{"support":<9}{"count":<7}{"confid.":<9}{"itemsets":<10}{"all rules":<11}' f'{"strong":<8}')
    for r in results:
        print(f'{r["min_support"]:<9}{r["min_count"]:<7}{r["min_confidence"]:<9}' f'{r["itemsets"]:<10}{r["all_rules"]:<11}{r["strong_rules"]:<8}')


def print_details(results):
    shown = set()
    for r in results:
        sup = r['min_support']
        if sup not in shown:
            shown.add(sup)
            print(f'\nMINIMUM SUPPORT: {sup} (count={r["min_count"]})')
            for k, level in enumerate(r['levels'], 1):
                print(f'L{k}:')
                for itemset, count in level.items():
                    print(f'  {itemset}: count={count}, support={count/r["n_transactions"]:.2f}')
            print('ALL ASSOCIATION RULES:')
            for rule in r['association_rules']:
                print(show_rule(rule))
        print(f'\nSTRONG RULES: support={sup}, confidence={r["min_confidence"]}')
        for rule in r['rules']:
            print(show_rule(rule))


def main():
    file_path = Path(__file__).with_name('Horizontal_Format.xlsx')
    transactions = read_transactions(file_path)
    print('Transactions:', transactions)
    print('Vertical database:', convert_to_vertical(transactions))
    results = run_experiments(transactions, [0.2, 0.4, 0.6, 0.8], [0.5, 0.6, 0.7, 0.8])
    print_details(results)
    print_comparison_table(results)

if __name__ == '__main__':
    main()
