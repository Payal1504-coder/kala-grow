import { _t } from '@web/core/l10n/translation';
import { patch } from '@web/core/utils/patch';

import { PaymentForm } from '@payment/interactions/payment_form';

patch(PaymentForm.prototype, {

    /**
     * @override
     */
    setup() {
        super.setup();
        this.submitButtons = document.querySelectorAll('[adapt-label-for-cod="True"]');
        this.submitButtonDefaultLabel = this.submitButtons[0]?.textContent;
    },


     /**
     * Override of `payment`.
     *
     * @private
     * @param {HTMLInputElement} radio - The radio button linked to the payment option.
     * @return {void}
     */
     async _expandInlineForm(radio) {
         this.submitButtons.forEach(button => {
             if (radio.dataset.paymentMethodCode === 'cash_on_delivery') {
                 button.textContent = _t("Place order");
             } else if (button.textContent !== this.submitButtonDefaultLabel) {
                 button.textContent = this.submitButtonDefaultLabel;
             }
         });
         await super._expandInlineForm(...arguments);
     }

});
