import json
import unittest
from unittest.mock import patch
from datetime import date, timedelta
from footy import odds_api, weekend


class WeekendTests(unittest.TestCase):
    def test_friday_through_monday_share_a_round(self):
        friday = date(2026, 12, 4)
        self.assertEqual([weekend(friday + timedelta(days=i)) for i in range(7)],
                         [friday, friday, friday, friday, None, None, None])


class OddsTests(unittest.TestCase):
    def test_live_adapter_requests_both_leagues_and_preserves_prices(self):
        sample = {"bookmakers": [{"markets": [{"key": "h2h", "outcomes": [{"price": 2.5}]}]}]}
        with patch.dict("os.environ", {"ODDS_API_KEY": "test"}), patch("footy.fetch") as fetch, patch("footy.snapshot") as save:
            fetch.return_value = json.dumps([sample]).encode()
            odds_api()
            urls = [call.args[0] for call in fetch.call_args_list]
            self.assertEqual([url.split("/sports/")[1].split("/")[0] for url in urls],
                             ["soccer_epl", "soccer_efl_champ"])
            self.assertEqual(save.call_args.args[2], [sample, sample])


if __name__ == "__main__":
    unittest.main()
