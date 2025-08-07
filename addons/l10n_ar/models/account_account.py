from odoo import fields, models


class AccountAccount(models.Model):
    _inherit = 'account.account'

    l10n_ar_arca_activity_id = fields.Many2one(
        'l10n_ar.arca.activity',
        string='Associated ARCA Activity',
        help="Activity associated with this account. If not set, the company's default activity will be used."
    )
