STATUS_VALUES = {

    "LC": 0,

    "NT": 1,

    "VU": 2,

    "EN": 3,

    "CR": 4

}



def get_more_endangered(first, second):

    first_value = STATUS_VALUES[first.status]

    second_value = STATUS_VALUES[second.status]


    if first_value >= second_value:

        return first

    return second