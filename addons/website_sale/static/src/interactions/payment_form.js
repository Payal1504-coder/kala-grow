import { patch } from '@web/core/utils/patch';

import { PaymentForm } from '@payment/interactions/payment_form';

patch(PaymentForm.prototype, {

     /**
      * Create an event listener for the payment button located outside the payment form.
      * @override
     */
     setup() {
         const submitButtons = document.querySelectorAll('button[name="o_payment_submit_button"]');
         submitButtons.forEach(submitButton => {
             if (!this.el.contains(submitButton)) {  // If the button outside the payment form.
                 // Add an event listener to the button to submit the payment form.
                 submitButton.addEventListener('click', ev => this.submitForm(ev))
             }
         });
         super.setup(...arguments);
     }

});
