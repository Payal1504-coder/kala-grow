import { Component, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { useService } from "@web/core/utils/hooks";

export class AutofocusWarning extends Component {
    static template = "discuss.autofocusWarning";
    static props = {};

    setup() {
        super.setup();
        this.rtc = useService("discuss.rtc");
        this.store = useService("mail.store");
        this.state = useState({
            visible: false,
            timeout: null,
        });

        this.env.bus.addEventListener(
            "CALL:REQUEST_DISABLE_AUTOFOCUS",
            this.showWarning.bind(this)
        );
    }

    showWarning() {
        this.state.visible = true;
        if (this.state.timeout) {
            browser.clearTimeout(this.state.timeout);
        }
        // Hide after 5 seconds
        this.state.timeout = browser.setTimeout(() => {
            this.state.visible = false;
            this.state.timeout = null;
        }, 5000);
    }

    onClickTurnOff() {
        this.store.settings.setCameraAutoFocus(false);
        this.state.visible = false;
        if (this.state.timeout) {
            browser.clearTimeout(this.state.timeout);
            this.state.timeout = null;
        }
    }

    onClickClose() {
        this.state.visible = false;
        if (this.state.timeout) {
            browser.clearTimeout(this.state.timeout);
            this.state.timeout = null;
        }
    }
}
