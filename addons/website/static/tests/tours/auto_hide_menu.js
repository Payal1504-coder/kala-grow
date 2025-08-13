import { registerWebsitePreviewTour } from "@website/js/tours/tour_utils";

registerWebsitePreviewTour(
    "website_auto_hide_menu",
    {
        edition: true,
        url: "/",
    },
    () => [
        {
            content: "Check that the navbar items dropdown isn't first",
            trigger: ":iframe nav #top_menu :not(.o_extra_menu_items:first-child)",
        },
        {
            content: "Click on the navbar",
            trigger: ":iframe nav",
            run: "click",
        },
        {
            content: "Change content width",
            trigger: ".hb-row[data-label='Content Width'] .o-hb-btn[title='Small']",
            run: "click",
        },
        {
            content: "Ensure that all the navbar links have been hidden in the dropdown",
            trigger: ":iframe nav #top_menu .o_extra_menu_items:first-child",
        },
    ]
);
