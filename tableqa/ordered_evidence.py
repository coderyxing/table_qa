"""Produce column-specific order witnesses without changing raw cell values."""
from decimal import Decimal
import re


NUMBER = re.compile(r'([£$€]?)([+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?)(%?)')


def linked_values(table, question):
    """Resolve literal quantity mentions as rows and consecutive season spans as intervals."""
    out = []
    for col, header in enumerate(table['headers']):
        label = header.strip().casefold()
        if not label:
            continue
        mentions = set(re.findall(r'(?<![\w.,+−-])([0-9]+(?:\.[0-9]+)?)\s+'
                                  + re.escape(label) + r'\b', question.casefold()))
        for i, row in enumerate(table['rows']):
            value = str(row[col]).strip()
            cell = f'r{i}:c{col}'
            if value in mentions:
                out.append(dict(cell=cell, field=header, value=value, same_row=row))
            if label not in ('season','seasons'):
                continue
            span = re.fullmatch(r'([1-9][0-9]{3})\s*[-–—/]\s*([0-9]{2}|[0-9]{4})',value)
            if span:
                start = int(span[1])
                if str(start+1).zfill(4)[-len(span[2]):] == span[2] and start < 9999:
                    out.append(dict(cell=cell, literal=value, start_year=start, end_year=start+1))
    return out


def order_witnesses(table):
    """List observed values only. Refuse mixed units or partially parsed columns."""
    headers, rows = table['headers'], table['rows']
    if any(len(row) != len(headers) for row in rows):
        raise ValueError('Nonrectangular source')
    result = []
    for col, header in enumerate(headers):
        groups, missing, summaries, free = {}, [], [], []
        units = set()
        for i, row in enumerate(rows):
            rid = f'r{i}'
            text = str(row[col]).strip()
            if str(row[0]).strip().casefold() in {'total','grand total','subtotal'}:
                summaries.append(rid)
                continue
            if text.casefold() in {'','-','–','—','n/a'}:
                missing.append(rid)
                continue
            if header.strip().casefold() == 'fee' and text.casefold() == 'free transfer':
                free.append(rid)
                continue
            match = NUMBER.fullmatch(text)
            if not match or (match[1] and match[3]):
                break
            units.add(match[1] + match[3])
            value = Decimal(match[2].replace(',',''))
            groups.setdefault(value, []).append(rid)
        else:
            if len(units) != 1 or (free and not units <= {'£','$','€'}):
                continue
            if free:
                groups.setdefault(Decimal(0), []).extend(free)
            if len(groups) < 2:
                continue
            result.append(dict(column=f'c{col}', header=header, unit=next(iter(units)),
                               ascending_observed=[[str(k),groups[k]] for k in sorted(groups)],
                               missing=missing, summary_rows=summaries, free_as_zero=free))
    return result
