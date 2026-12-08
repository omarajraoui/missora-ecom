import unittest

import server


class OwnerContractFilterTest(unittest.TestCase):
    def test_follows_the_search_profile_and_shows_unknown_contracts(self):
        wanted = {'freelance', 'cdi'}
        for contract, shown in (('Freelance', True), ('CDI', True), ('Freelance, CDI', True), ('', True),
                                ('Stage', False), ('CDD', False)):
            self.assertEqual(server._contract_wanted(contract, wanted), shown, contract)
        self.assertFalse(server._contract_wanted('CDI', {'freelance'}))


if __name__ == '__main__':
    unittest.main()
