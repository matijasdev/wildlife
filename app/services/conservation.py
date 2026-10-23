STATUS_INFO = {

    "LC": {
        "name": "Least Concern",
        "description":
        "The species is not currently at risk of extinction."
    },

    "NT": {
        "name": "Near Threatened",
        "description":
        "The species is close to qualifying for a threatened category."
    },

    "VU": {
        "name": "Vulnerable",
        "description":
        "The species faces a high risk of extinction."
    },

    "EN": {
        "name": "Endangered",
        "description":
        "The species faces a very high risk of extinction."
    },

    "CR": {
        "name": "Critically Endangered",
        "description":
        "The species faces an extremely high risk of extinction."
    }

}



def get_status_info(status):

    return STATUS_INFO[status]