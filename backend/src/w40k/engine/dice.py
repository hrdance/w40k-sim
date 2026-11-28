# Roll n dice, with optional modifier and number of sides. Returns a list of results.
from random import randint, random

def dice(n=1, d=6, modifier=0):

    output = []

    for die in range(n):
        result = randint(1, d) + modifier
        output.append(result)

    return output

roll = dice(n=1, d=6, modifier=0)
print(f"Rolled {len(roll)}d6: {roll}")

