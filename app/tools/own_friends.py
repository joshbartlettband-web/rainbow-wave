#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: its own friends, not in Rainbow mode (crew_art.py puts them after Rainbow mode's): their pictures,
drawn the way Rainbow mode draws its friends (tools/gen_kid_art.py's Pic)."""
import math


def own_icons(g):
    """Rainbow Wave's own friends' pictures, in Rainbow mode's way of drawing (gen_kid_art.Pic)"""
    def officedad():                    # OFFICE DAD: glasses, a moustache, a tie, a mug of coffee
        p = g.Pic()
        p.poly([(6, 47), (8, 34), (16, 30), (32, 30), (40, 34), (42, 47)], "mblue")          # his shirt
        p.poly([(18, 30), (24, 36), (30, 30)], "white")                                       # its collar
        p.poly([(22, 34), (26, 34), (27, 44), (24, 47), (21, 44)], "red")                    # the tie
        p.rect(22, 32, 26, 35, "dred")
        p.ball(24, 18, 12, 13, "tan", "dtan")                                                 # his head
        p.ell(12, 19, 2, 3, "tan"); p.ell(36, 19, 2, 3, "tan")                                # ears
        p.poly([(12, 13), (14, 6), (24, 3), (34, 6), (36, 13), (32, 9), (24, 8), (16, 9)], "dbrown")   # his hair
        for x in (19, 29):
            p.ell(x, 17, 5, 5, "dgrey"); p.ell(x, 17, 4, 4, "glass")                          # glasses
            p.dot_eye(x, 17)
        p.rect(23, 16, 25, 17, "dgrey")
        p.poly([(18, 25), (24, 23), (30, 25), (28, 27), (24, 25), (20, 27)], "dbrown")        # the moustache
        p.smile(24, 28, 3)
        p.cheek(15, 23); p.cheek(33, 23)
        p.rect(34, 36, 44, 46, "white"); p.ell(39, 36, 5, 1, "dbrown")                        # the mug
        p.ell(45, 41, 2, 3, None); p.line([(44, 38), (47, 39), (47, 43), (44, 44)], "white", 2)
        p.rect(36, 40, 42, 42, "red")
        p.line([(37, 33), (36, 30), (38, 27)], "dwhite", 1); p.line([(41, 33), (40, 30), (42, 27)], "dwhite", 1)
        return p.done()

    def bagpipe():                      # BAGPIPE: a plaid bag with a face, three drones with tassels, a chanter
        p = g.Pic()
        for x0, x1, top in ((15, 9, 5), (24, 22, 3), (33, 37, 6)):                            # the drones
            p.line([(x0, 22), (x1, top + 4)], "dbrown", 3)
            p.rect(x1 - 2, top, x1 + 2, top + 4, "dyellow")
        p.line([(15, 14), (33, 12)], "red", 1)                                                # a cord between them
        p.ell(30, 12, 2, 2, "red"); p.line([(30, 13), (29, 18)], "red", 1)                   # its tassel
        p.ball(24, 30, 17, 13, "red", "dred")                                                 # the bag
        for x in range(10, 40, 6):                                                            # its plaid
            p.line([(x, 19), (x, 42)], "dgreen", 1)
        for y in range(22, 42, 6):
            p.line([(8, y), (40, y)], "dgreen", 1)
        p.line([(10, 26), (38, 26)], "yellow", 1)
        p.ell(24, 31, 11, 8, "red")                                                            # the face's patch
        p.eye(20, 29, 3); p.eye(28, 29, 3)
        p.smile(24, 35, 3)
        p.cheek(16, 34); p.cheek(32, 34)
        p.line([(37, 37), (42, 43)], "dbrown", 3)                                             # the chanter
        p.line([(4, 22), (9, 26)], "dbrown", 2)                                               # the blowpipe
        return p.done()

    def skateboard():                   # SKATEBOARD: a deck with a face and a lightning bolt, wheels, kicked up
        p = g.Pic()
        p.poly([(3, 30), (8, 22), (40, 14), (46, 18), (44, 26), (10, 34)], "purple")          # the deck, tilted up
        p.poly([(6, 30), (10, 23), (40, 16), (44, 19), (42, 24), (11, 31)], "lpurple")
        p.poly([(18, 22), (30, 17), (26, 22), (34, 21), (20, 30), (24, 24)], "yellow")        # a bolt
        p.eye(14, 25, 3); p.eye(36, 18, 3)
        p.smile(25, 26, 3)
        for x, y in ((12, 36), (20, 34), (34, 30), (41, 28)):                                 # the trucks and wheels
            p.rect(x - 1, y - 3, x + 1, y - 1, "silver")
        for x, y in ((11, 40), (21, 38), (33, 34), (42, 32)):
            p.ball(x, y, 4, 4, "teal", "dmint")
            p.ell(x, y, 1, 1, "white")
        for x in (6, 14, 22):                                                                 # speed lines
            p.line([(x - 4, 44), (x + 2, 44)], "lblue", 1)
        return p.done()

    def sillygoose():                   # SILLY GOOSE: a white goose honking, wings up, a wobbly eye and a tongue out
        p = g.Pic()
        p.ell(13, 44, 5, 2, "orange"); p.ell(27, 44, 5, 2, "orange")                          # feet
        p.rect(14, 38, 15, 43, "orange"); p.rect(26, 38, 27, 43, "orange")
        p.ball(22, 33, 15, 10, "white", "dwhite")                                             # body
        p.poly([(33, 30), (44, 22), (42, 30), (36, 36)], "white")                             # tail, up
        p.poly([(8, 30), (2, 18), (14, 26)], "dwhite"); p.poly([(30, 28), (40, 14), (34, 30)], "dwhite")   # wings flapping
        p.line([(14, 26), (12, 14)], "white", 6)                                              # the neck
        p.ball(15, 10, 7, 7, "white", "dwhite")                                               # the head
        p.poly([(10, 7), (1, 10), (10, 13)], "orange")                                          # the beak, open
        p.poly([(9, 13), (2, 14), (9, 16)], "dorange")
        p.ell(5, 14, 2, 1, "pink")                                                            # its tongue
        p.eye(14, 7, 3); p.eye(19, 8, 2)                                                      # (one big, one small)
        p.cheek(18, 13)
        return p.done()

    def coolsun():                      # COOL SUN: a sun in shades, smiling, rays all round
        p = g.Pic()
        for k in range(12):                                                                   # the rays
            a = 2 * math.pi * k / 12
            c, s = math.cos(a), math.sin(a)
            p.poly([(24 + 15 * c - 4 * s, 24 + 15 * s + 4 * c), (24 + 21 * c, 24 + 21 * s),
                    (24 + 15 * c + 4 * s, 24 + 15 * s - 4 * c)], "orange" if k % 2 else "gold")
        p.ball(24, 24, 15, 15, "yellow", "dyellow")
        p.poly([(11, 19), (37, 19), (36, 23), (32, 26), (27, 25), (24, 22), (21, 25), (16, 26), (12, 23)], "black")   # shades
        p.line([(14, 21), (17, 20)], "mblue", 1); p.line([(29, 21), (32, 20)], "mblue", 1)
        p.line([(17, 30), (20, 33), (28, 33), (31, 30)], "dorange", 2)                         # a big smile
        p.cheek(14, 30); p.cheek(34, 30)
        return p.done()

    return [("OFFICE DAD", officedad), ("BAGPIPE", bagpipe), ("SKATEBOARD", skateboard),
            ("SILLY GOOSE", sillygoose), ("COOL SUN", coolsun)]
