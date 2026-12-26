from web.saying import say

CREW = {
    1: "Walt",
    2: "Ines",
    3: "Rosa",
    4: "Gus",
    5: "Mabel",
    6: "Theo",
    7: "Nadia",
    8: "Earl",
    9: "Pim",
    10: "Otis",
    11: "Fern",
    12: "Hank",
    13: "Dot",
    14: "Cruz",
    15: "Vera",
    16: "Moe",
    17: "Lena",
    18: "Rudy",
    19: "Opal",
    20: "Bert",
    21: "Gwen",
    22: "Ray",
    23: "Sal",
    24: "Iris",
    25: "Abe",
    26: "June",
    27: "Kip",
    28: "Nell",
}


def name_of(worker: int) -> str:
    if not worker:
        return say("Nobody")
    return CREW.get(worker) or say("Worker {number}", number=worker)
