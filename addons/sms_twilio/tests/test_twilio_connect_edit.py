from requests import Response

from odoo.addons.sms.tests.common import SMSCase
from odoo.addons.sms_twilio.tests.common import MockSmsTwilioApi
from odoo.tests import tagged, users
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'twilio', 'tmp')
class TestSmsTwilio(MockSmsTwilioApi, SMSCase, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.user_admin = cls.env.ref("base.user_admin")
        cls._setup_sms_twilio(cls.user_admin.company_id)

    @classmethod
    def _request_handler(cls, session, request, **kwargs):
        url = request.url
        if url.startswith('https://api.twilio.com/2010-04-01/Accounts'):
            response = Response()
            response.status_code = 200
            if url.endswith('IncomingPhoneNumbers.json'):
                response.json = lambda: {
                    'incoming_phone_numbers': [
                        {
                            'phone_number': 'zboing',
                        },
                    ],
                }
                return response
        return super()._request_handler(session, request, **kwargs)

    @users('admin')
    def test_misc(self):
        wizard = self.env["sms.twilio.account.manage"].create({})
        wizard.reload_numbers()
