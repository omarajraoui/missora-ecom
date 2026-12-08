from datetime import date
import json
import unittest
from src.offer_lifecycle import refresh_age, deduplicate
from src.french_jobs import parse_freelancerepublik_detail, parse_freework


class OfferLifecycleTests(unittest.TestCase):
    def test_age_advances_and_expiry_is_preserved(self):
        offer={'days_ago':2,'valid_through':'2026-10-28'}
        refresh_age(offer,'2026-10-27',today=date(2026,10,30))
        self.assertEqual(offer['days_ago'],5)
        self.assertEqual(offer['availability_status'],'expired')

    def test_tracking_urls_dedup_but_application_link_unchanged(self):
        first={'title':'Java','company':'Company','location':'Paris','url':'https://example.test/job?utm_source=api'}
        second={**first,'url':'https://example.test/job?utm_source=other'}
        third={**first,'url':'https://example.test/job-lyon','location':'Lyon'}
        offers=deduplicate([first,second,third])
        self.assertEqual(len(offers),2)
        self.assertEqual(offers[0]['url'],first['url'])

    def test_anonymous_clients_are_not_merged_by_title(self):
        offers=deduplicate([{'title':'Java','company':'','url':'https://example.test/1'}, {'title':'Java','company':'','url':'https://example.test/2'}])
        self.assertEqual(len(offers),2)

    def test_frk_requires_contractor_and_retains_dates(self):
        job={'@type':'JobPosting','title':'Java','description':'Java Spring Boot','employmentType':'CONTRACTOR','datePosted':'2026-10-27T12:00:00Z','validThrough':'2026-11-01','jobLocation':{'address':{'addressLocality':'Paris'}}}
        html='<script type="application/ld+json">'+json.dumps(job)+'</script>'
        offer=parse_freelancerepublik_detail(html,'https://www.freelancerepublik.com/missions/java')
        self.assertEqual(offer['contract'],'Freelance')
        self.assertEqual(offer['published_at'],'2026-10-27')
        self.assertIsNone(parse_freelancerepublik_detail(html.replace('CONTRACTOR','FULL_TIME'),'https://www.freelancerepublik.com/missions/java'))

    def test_freework_catalogue_preserves_freelance_option_and_unknown_remote(self):
        data=[{'title':1,'contracts':2,'description':5,'slug':6,'id':7,'company':8,'location':10,'publishedAt':12},'Java',[3,4],'contractor','permanent','Java Spring Boot','java',12,{'name':9},'Recruiter',{'label':11},'Paris','2026-10-27T00:00:00Z']
        html='<a href="/fr/tech-it/job-mission/developpeur/java">Java</a><script id="__NUXT_DATA__" type="application/json">'+json.dumps(data)+'</script>'
        offer=parse_freework(html)[0]
        self.assertEqual(offer['contract'],'Freelance, CDI')
        self.assertEqual(offer['remote'],'')
        self.assertEqual(offer['url'],'https://www.free-work.com/fr/tech-it/job-mission/developpeur/java')
