import unittest

from tableqa.ordered_evidence import order_witnesses, linked_values


class OrderTests(unittest.TestCase):
    def test_duplicate_quantities(self):
        table = dict(headers=['City','Seats'],rows=[['A','12'],['B','12'],['C','112']])
        links = linked_values(table,'Who held 12 seats?')
        self.assertEqual([x['cell'] for x in links],['r0:c1','r1:c1'])
        self.assertEqual([x['same_row'][0] for x in links],['A','B'])
        self.assertEqual(linked_values(table,'Who held 1,112 seats?'),[])

    def test_spans(self):
        table = dict(headers=['Season'],rows=[['1999–00'],['2020/2021'],['2020-22'],['Total']])
        self.assertEqual([x['end_year'] for x in linked_values(table,'When?')],[2000,2021])

    def test_rank_lane(self):
        rank,lane = order_witnesses(dict(headers=['Rank','Lane'],rows=[['-','2'],['4','1'],['5','3']]))
        self.assertEqual(rank['missing'],['r0'])
        self.assertEqual(rank['ascending_observed'][-1],['5',['r2']])
        self.assertEqual(lane['ascending_observed'][0],['1',['r1']])

    def test_currency_ties(self):
        table = dict(headers=['Fee'],rows=[['£1,250'],['Free transfer'],['£1250.00']])
        self.assertEqual(order_witnesses(table)[0]['ascending_observed'],
                         [['0',['r1']],['1250',['r0','r2']]])
        for bad in ['€34','£1,2','approx 10','£45%','0.4 mph']:
            self.assertFalse(order_witnesses(dict(headers=['Fee'],rows=table['rows']+[[bad]])))

    def test_distinct_axes(self):
        votes,seats = order_witnesses(dict(headers=['party','votes','seats'],
            rows=[['A','51','4'],['B','49','5'],['Total','100','9']]))
        self.assertEqual(votes['ascending_observed'][-1][1],['r0'])
        self.assertEqual(seats['ascending_observed'][-1][1],['r1'])
        self.assertEqual(seats['summary_rows'],['r2'])
