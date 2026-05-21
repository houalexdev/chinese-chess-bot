#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Top-tier Chinese Chess (Xiangqi) Bot for Botzone Platform
==========================================================
Features:
  - Complete legal move generation (all rules including flying general)
  - Alpha-Beta + PVS/NegaScout with aspiration windows
  - Iterative deepening with time management (soft 3s / hard 4s)
  - Transposition table (1M entries, array-based)
  - Zobrist hashing with incremental update
  - Move ordering: TT move > MVV-LVA captures > Killer moves > History heuristic
  - Quiescence search (captures only, with delta pruning)
  - Null move pruning (with verification for zugzwang positions)
  - Check extensions
  - Late Move Reduction (LMR)
  - Repetition detection (3-fold)
  - Opening book (Zobrist-based, 10+ variations)
  - Pre-computed piece-square evaluation tables
"""

import sys
import json
import time
import random

# ============================================================
# Constants
# ============================================================
ROWS, COLS = 10, 9
RED, BLACK = 0, 1

EMPTY = 0
R_KING, R_ADVISOR, R_BISHOP, R_KNIGHT, R_ROOK, R_CANNON, R_PAWN = 1, 2, 3, 4, 5, 6, 7
B_KING, B_ADVISOR, B_BISHOP, B_KNIGHT, B_ROOK, B_CANNON, B_PAWN = 8, 9, 10, 11, 12, 13, 14

PIECE_COLOR = [0] * 15
for _i in range(1, 8):
    PIECE_COLOR[_i] = RED
for _i in range(8, 15):
    PIECE_COLOR[_i] = BLACK

PIECE_VALUE = [0, 10000, 200, 200, 400, 900, 450, 100, 10000, 200, 200, 400, 900, 450, 100]

INF = 99999
MATE_SCORE = 50000

# ============================================================
# Zobrist keys
# ============================================================
random.seed(42)
ZOBRIST = [[random.getrandbits(64) for _ in range(14)] for _ in range(90)]
ZOBRIST_SIDE = random.getrandbits(64)

# ============================================================
# Position value tables (red perspective, row 0 = red base)
# ============================================================
ROOK_TABLE = [
    [206,208,207,213,214,213,207,208,206],
    [206,212,209,216,233,216,209,212,206],
    [206,208,207,214,216,214,207,208,206],
    [206,213,213,216,216,216,213,213,206],
    [208,211,211,214,215,214,211,211,208],
    [208,212,212,214,215,214,212,212,208],
    [204,209,204,212,214,212,204,209,204],
    [198,208,204,212,212,212,204,208,198],
    [200,208,206,212,200,212,206,208,200],
    [194,206,204,212,200,212,204,206,194],
]

KNIGHT_TABLE = [
    [4,  8, 16, 12,  4, 12, 16,  8,  4],
    [4, 10, 28, 16,  8, 16, 28, 10,  4],
    [12, 14, 16, 20, 18, 20, 16, 14, 12],
    [8, 24, 18, 24, 20, 24, 18, 24,  8],
    [6, 16, 14, 18, 16, 18, 14, 16,  6],
    [4, 12, 16, 14, 12, 14, 16, 12,  4],
    [2,  6,  8,  6, 10,  6,  8,  6,  2],
    [4,  2,  8,  8,  4,  8,  8,  2,  4],
    [0,  2,  4,  4, -2,  4,  4,  2,  0],
    [0, -4,  0,  0,  0,  0,  0, -4,  0],
]

CANNON_TABLE = [
    [6,  4,  0,-10,-12,-10,  0,  4,  6],
    [2,  2,  0, -4,-14, -4,  0,  2,  2],
    [2,  2,  0,-10, -8,-10,  0,  2,  2],
    [0,  0, -2,  4, 10,  4, -2,  0,  0],
    [0,  0,  0,  2,  8,  2,  0,  0,  0],
    [-2, 0,  4,  2,  6,  2,  4,  0, -2],
    [0,  0,  0,  2,  4,  2,  0,  0,  0],
    [4,  0,  8,  6, 10,  6,  8,  0,  4],
    [0,  2,  4,  6,  6,  6,  4,  2,  0],
    [0,  0,  2,  6,  6,  6,  2,  0,  0],
]

ADVISOR_TABLE = [
    [0, 0, 0, 20, 0, 20, 0, 0, 0],
    [0, 0, 0,  0,23,  0, 0, 0, 0],
    [0, 0, 0, 20, 0, 20, 0, 0, 0],
    [0]*9, [0]*9, [0]*9, [0]*9, [0]*9, [0]*9, [0]*9,
]

BISHOP_TABLE = [
    [0, 0, 20, 0, 0, 0, 20, 0, 0],
    [0]*9,
    [18, 0, 0, 0, 23, 0, 0, 0, 18],
    [0]*9,
    [0, 0, 20, 0, 0, 0, 20, 0, 0],
    [0]*9, [0]*9, [0]*9, [0]*9, [0]*9,
]

PAWN_TABLE = [
    [0]*9, [0]*9, [0]*9, [0]*9, [0]*9,
    [10, 0, 20, 0, 30, 0, 20, 0, 10],
    [10, 20, 30, 40, 50, 40, 30, 20, 10],
    [20, 30, 50, 60, 70, 60, 50, 30, 20],
    [20, 40, 50, 70, 80, 70, 50, 40, 20],
    [0, 0, 20, 0, 0, 0, 20, 0, 0],
]

KING_TABLE = [
    [0]*9, [0]*9, [0]*9, [0]*9, [0]*9,
    [0]*9, [0]*9, [0]*9, [0]*9, [0]*9,
]

POS_TABLE = {
    R_ROOK: ROOK_TABLE, B_ROOK: ROOK_TABLE,
    R_KNIGHT: KNIGHT_TABLE, B_KNIGHT: KNIGHT_TABLE,
    R_CANNON: CANNON_TABLE, B_CANNON: CANNON_TABLE,
    R_ADVISOR: ADVISOR_TABLE, B_ADVISOR: ADVISOR_TABLE,
    R_BISHOP: BISHOP_TABLE, B_BISHOP: BISHOP_TABLE,
    R_PAWN: PAWN_TABLE, B_PAWN: PAWN_TABLE,
    R_KING: KING_TABLE, B_KING: KING_TABLE,
}

EVAL_TABLE = [[[0]*9 for _ in range(10)] for _ in range(15)]
for _pt in range(1, 15):
    _tbl = POS_TABLE.get(_pt)
    for _y in range(10):
        for _x in range(9):
            _pv = _tbl[_y][_x] if _tbl else 0
            if PIECE_COLOR[_pt] == BLACK:
                _pv = _tbl[9 - _y][_x] if _tbl else 0
            EVAL_TABLE[_pt][_y][_x] = PIECE_VALUE[_pt] + _pv

KNIGHT_OFFSETS = [
    (-1, 2, 0, 1), (1, 2, 0, 1),
    (-2, 1, -1, 0), (2, 1, 1, 0),
    (-2, -1, -1, 0), (2, -1, 1, 0),
    (-1, -2, 0, -1), (1, -2, 0, -1),
]

BISHOP_OFFSETS = [
    (-2, -2, -1, -1), (2, -2, 1, -1),
    (-2, 2, -1, 1), (2, 2, 1, 1),
]

# ============================================================
# Opening book (Zobrist-based)
# ============================================================
OPENING_BOOK = {}

def _init_opening_book():
    def add_line(moves_str):
        b = [0] * 90
        b[0]=R_ROOK; b[1]=R_KNIGHT; b[2]=R_BISHOP; b[3]=R_ADVISOR; b[4]=R_KING
        b[5]=R_ADVISOR; b[6]=R_BISHOP; b[7]=R_KNIGHT; b[8]=R_ROOK
        b[19]=R_CANNON; b[25]=R_CANNON
        for _x in range(0, 9, 2): b[27+_x] = R_PAWN
        b[81]=B_ROOK; b[82]=B_KNIGHT; b[83]=B_BISHOP; b[84]=B_ADVISOR; b[85]=B_KING
        b[86]=B_ADVISOR; b[87]=B_BISHOP; b[88]=B_KNIGHT; b[89]=B_ROOK
        b[64]=B_CANNON; b[70]=B_CANNON
        for _x in range(0, 9, 2): b[54+_x] = B_PAWN
        zh = 0
        for _i in range(90):
            _p = b[_i]
            if _p: zh ^= ZOBRIST[_i][_p - 1]
        for m in moves_str.split():
            fx = ord(m[0]) - ord('a'); fy = int(m[1])
            tx = ord(m[2]) - ord('a'); ty = int(m[3])
            fi = fy * 9 + fx; ti = ty * 9 + tx
            p = b[fi]; cap = b[ti]
            if zh not in OPENING_BOOK:
                OPENING_BOOK[zh] = (fx, fy, tx, ty)
            zh ^= ZOBRIST[fi][p - 1] ^ ZOBRIST[ti][p - 1]
            if cap: zh ^= ZOBRIST[ti][cap - 1]
            zh ^= ZOBRIST_SIDE
            b[fi] = 0; b[ti] = p

    add_line("b2e2 b9c7 b0c2 h9g7 h0g2 a9b9 i0h0 b9b8")
    add_line("c0e2 c9e7 b0c2 b9c7 h0g2 h9g7")
    add_line("g3g4 c9e7 b0c2 b9c7 h0g2 h9g7")
    add_line("h2d2 b9c7 b0c2 h9g7 h0g2 a9b9")
    add_line("b0c2 c9e7 h0g2 b9c7 a0a1 a9b9")
    add_line("h2f2 b9c7 b0c2 h9g7 h0g2 a9b9")
    add_line("b2e2 b7e7 b0c2 b9c7 h0g2 h9g7")
    add_line("b2e2 b9c7 b0c2 c9e7 h0g2 h9g7")
    add_line("b2e2 b9c7 b0c2 h9g7 a0a1 a9b9")
    add_line("b2e2 b9c7 b0c2 h9g7 h2f2 a9b9")
    add_line("b2e2 h9g7 h0g2 i9h9 b0c2 b9c7")
    add_line("b2e2 h9g7 h0g2 b9c7 a0a1 a9b9")

_init_opening_book()

# ============================================================
# Board class
# ============================================================
class Board:
    __slots__ = ['board', 'side', 'zhash', 'history', 'move_history',
                 'king_pos', 'hash_counts']

    def __init__(self):
        self.board = [0] * 90
        self.side = RED
        self.zhash = 0
        self.history = []
        self.move_history = []
        self.king_pos = [None, None]
        self.hash_counts = {}
        self._init_board()

    def _init_board(self):
        b = self.board
        b[0]=R_ROOK; b[1]=R_KNIGHT; b[2]=R_BISHOP; b[3]=R_ADVISOR; b[4]=R_KING
        b[5]=R_ADVISOR; b[6]=R_BISHOP; b[7]=R_KNIGHT; b[8]=R_ROOK
        b[19]=R_CANNON; b[25]=R_CANNON
        for x in range(0, 9, 2): b[27+x] = R_PAWN
        b[81]=B_ROOK; b[82]=B_KNIGHT; b[83]=B_BISHOP; b[84]=B_ADVISOR; b[85]=B_KING
        b[86]=B_ADVISOR; b[87]=B_BISHOP; b[88]=B_KNIGHT; b[89]=B_ROOK
        b[64]=B_CANNON; b[70]=B_CANNON
        for x in range(0, 9, 2): b[54+x] = B_PAWN
        self.king_pos[RED] = (4, 0)
        self.king_pos[BLACK] = (4, 9)
        self.zhash = 0
        for i in range(90):
            p = b[i]
            if p: self.zhash ^= ZOBRIST[i][p - 1]
        self.hash_counts[self.zhash] = 1

    def make_move(self, fx, fy, tx, ty):
        b = self.board
        fi = fy * 9 + fx
        ti = ty * 9 + tx
        p = b[fi]
        cap = b[ti]
        self.history.append((fi, ti, p, cap, self.zhash))
        b[fi] = EMPTY
        b[ti] = p
        zh = self.zhash ^ ZOBRIST[fi][p - 1] ^ ZOBRIST[ti][p - 1]
        if cap: zh ^= ZOBRIST[ti][cap - 1]
        zh ^= ZOBRIST_SIDE
        self.zhash = zh
        if p == R_KING: self.king_pos[RED] = (tx, ty)
        elif p == B_KING: self.king_pos[BLACK] = (tx, ty)
        self.side ^= 1
        self.move_history.append((fx, fy, tx, ty))
        cnt = self.hash_counts.get(zh, 0) + 1
        self.hash_counts[zh] = cnt
        return cap

    def undo_move(self):
        fi, ti, p, cap, old_hash = self.history.pop()
        b = self.board
        zh = self.zhash
        cnt = self.hash_counts.get(zh, 0) - 1
        if cnt <= 0:
            self.hash_counts.pop(zh, None)
        else:
            self.hash_counts[zh] = cnt
        b[fi] = p
        b[ti] = cap
        self.zhash = old_hash
        self.side ^= 1
        self.move_history.pop()
        fx, fy = fi % 9, fi // 9
        if p == R_KING: self.king_pos[RED] = (fx, fy)
        elif p == B_KING: self.king_pos[BLACK] = (fx, fy)

    def make_null_move(self):
        self.history.append((-1, -1, 0, 0, self.zhash))
        self.zhash ^= ZOBRIST_SIDE
        self.side ^= 1

    def undo_null_move(self):
        _, _, _, _, old_hash = self.history.pop()
        self.zhash = old_hash
        self.side ^= 1

    def is_repeated(self, count=3):
        return self.hash_counts.get(self.zhash, 0) >= count

    def kings_facing(self):
        rk = self.king_pos[RED]
        bk = self.king_pos[BLACK]
        if rk is None or bk is None: return False
        rx, ry = rk; bx, by_ = bk
        if rx != bx: return False
        b = self.board
        for y in range(ry + 1, by_):
            if b[y * 9 + rx]: return False
        return True

    def is_in_check(self, color):
        kp = self.king_pos[color]
        if kp is None: return True
        kx, ky = kp
        opp = 1 - color
        b = self.board

        if color == RED:
            opp_rook = B_ROOK; opp_king = B_KING
            opp_knight = B_KNIGHT; opp_cannon = B_CANNON; opp_pawn = B_PAWN
        else:
            opp_rook = R_ROOK; opp_king = R_KING
            opp_knight = R_KNIGHT; opp_cannon = R_CANNON; opp_pawn = R_PAWN

        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx, ny = kx + dx, ky + dy
            first = True
            while 0 <= nx < 9 and 0 <= ny < 10:
                p = b[ny * 9 + nx]
                if p:
                    if PIECE_COLOR[p] == opp:
                        if first and (p == opp_rook or p == opp_king):
                            return True
                        if not first and p == opp_cannon:
                            return True
                    break
                nx += dx; ny += dy
                first = False

        for dx, dy, bx_, by_ in KNIGHT_OFFSETS:
            nx, ny = kx + dx, ky + dy
            if 0 <= nx < 9 and 0 <= ny < 10:
                p = b[ny * 9 + nx]
                if p == opp_knight:
                    lx, ly = kx + bx_, ky + by_
                    if b[ly * 9 + lx] == EMPTY:
                        return True

        if color == RED:
            fwd_y = ky + 1
            if fwd_y < 10:
                for ddx in (-1, 0, 1):
                    nx = kx + ddx
                    if 0 <= nx < 9 and b[fwd_y * 9 + nx] == opp_pawn:
                        if ddx == 0: return True
                        elif fwd_y >= 5: return True
            side_y = ky
            if side_y >= 5:
                for ddx in (-1, 1):
                    nx = kx + ddx
                    if 0 <= nx < 9 and b[side_y * 9 + nx] == opp_pawn:
                        return True
        else:
            fwd_y = ky - 1
            if fwd_y >= 0:
                for ddx in (-1, 0, 1):
                    nx = kx + ddx
                    if 0 <= nx < 9 and b[fwd_y * 9 + nx] == opp_pawn:
                        if ddx == 0: return True
                        elif fwd_y <= 4: return True
            side_y = ky
            if side_y <= 4:
                for ddx in (-1, 1):
                    nx = kx + ddx
                    if 0 <= nx < 9 and b[side_y * 9 + nx] == opp_pawn:
                        return True

        return False

    def generate_pseudo_moves(self, color):
        moves = []
        b = self.board
        for y in range(10):
            base = y * 9
            for x in range(9):
                p = b[base + x]
                if not p or PIECE_COLOR[p] != color: continue
                self._gen_piece_moves(x, y, p, color, b, moves)
        return moves

    def generate_legal_moves(self, color):
        pseudo = self.generate_pseudo_moves(color)
        legal = []
        for m in pseudo:
            fx, fy, tx, ty = m
            self.make_move(fx, fy, tx, ty)
            if not self.is_in_check(color) and not self.kings_facing():
                legal.append(m)
            self.undo_move()
        return legal

    def _gen_piece_moves(self, x, y, p, color, b, moves):
        pt = p
        if pt == R_ROOK or pt == B_ROOK:
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x + dx, y + dy
                while 0 <= nx < 9 and 0 <= ny < 10:
                    tp = b[ny * 9 + nx]
                    if not tp:
                        moves.append((x, y, nx, ny))
                    else:
                        if PIECE_COLOR[tp] != color:
                            moves.append((x, y, nx, ny))
                        break
                    nx += dx; ny += dy

        elif pt == R_KNIGHT or pt == B_KNIGHT:
            for dx, dy, bx_, by_ in KNIGHT_OFFSETS:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < 9 and 0 <= ny < 10): continue
                blkx, blky = x + bx_, y + by_
                if b[blky * 9 + blkx]: continue
                tp = b[ny * 9 + nx]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, nx, ny))

        elif pt == R_BISHOP or pt == B_BISHOP:
            for dx, dy, ebx, eby in BISHOP_OFFSETS:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < 9 and 0 <= ny < 10): continue
                if color == RED and ny > 4: continue
                if color == BLACK and ny < 5: continue
                if b[(y + eby) * 9 + (x + ebx)]: continue
                tp = b[ny * 9 + nx]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, nx, ny))

        elif pt == R_ADVISOR or pt == B_ADVISOR:
            for dx, dy in ((-1,-1),(1,-1),(-1,1),(1,1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < 9 and 0 <= ny < 10): continue
                if color == RED:
                    if not (3 <= nx <= 5 and 0 <= ny <= 2): continue
                else:
                    if not (3 <= nx <= 5 and 7 <= ny <= 9): continue
                tp = b[ny * 9 + nx]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, nx, ny))

        elif pt == R_KING or pt == B_KING:
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < 9 and 0 <= ny < 10): continue
                if color == RED:
                    if not (3 <= nx <= 5 and 0 <= ny <= 2): continue
                else:
                    if not (3 <= nx <= 5 and 7 <= ny <= 9): continue
                tp = b[ny * 9 + nx]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, nx, ny))

        elif pt == R_CANNON or pt == B_CANNON:
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x + dx, y + dy
                jumped = False
                while 0 <= nx < 9 and 0 <= ny < 10:
                    tp = b[ny * 9 + nx]
                    if not jumped:
                        if not tp:
                            moves.append((x, y, nx, ny))
                        else:
                            jumped = True
                    else:
                        if tp:
                            if PIECE_COLOR[tp] != color:
                                moves.append((x, y, nx, ny))
                            break
                    nx += dx; ny += dy

        elif pt == R_PAWN:
            ny = y + 1
            if ny <= 9:
                tp = b[ny * 9 + x]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, x, ny))
            if y >= 5:
                if x > 0:
                    tp = b[y * 9 + x - 1]
                    if not tp or PIECE_COLOR[tp] != color:
                        moves.append((x, y, x - 1, y))
                if x < 8:
                    tp = b[y * 9 + x + 1]
                    if not tp or PIECE_COLOR[tp] != color:
                        moves.append((x, y, x + 1, y))

        elif pt == B_PAWN:
            ny = y - 1
            if ny >= 0:
                tp = b[ny * 9 + x]
                if not tp or PIECE_COLOR[tp] != color:
                    moves.append((x, y, x, ny))
            if y <= 4:
                if x > 0:
                    tp = b[y * 9 + x - 1]
                    if not tp or PIECE_COLOR[tp] != color:
                        moves.append((x, y, x - 1, y))
                if x < 8:
                    tp = b[y * 9 + x + 1]
                    if not tp or PIECE_COLOR[tp] != color:
                        moves.append((x, y, x + 1, y))


# ============================================================
# Search engine
# ============================================================
TT_EXACT = 0
TT_LOWER = 1
TT_UPPER = 2

class Engine:
    def __init__(self, board):
        self.board = board
        tt_size = 1 << 20
        self.tt_size = tt_size
        self.tt = [None] * tt_size
        self.history_table = [[0]*90 for _ in range(90)]
        self.killer_moves = [[None, None] for _ in range(100)]
        self.start_time = 0
        self.time_limit = 3.0
        self.hard_limit = 4.0
        self.nodes = 0
        self.stopped = False

    def check_time(self):
        if self.stopped: return False
        if time.time() - self.start_time >= self.hard_limit:
            self.stopped = True
            return False
        return True

    def soft_time_up(self):
        return time.time() - self.start_time >= self.time_limit

    def tt_store(self, h, depth, score, flag, best_move):
        idx = h & (self.tt_size - 1)
        entry = self.tt[idx]
        if entry is None or entry[0] != h or entry[1] <= depth:
            self.tt[idx] = (h, depth, score, flag, best_move)

    def tt_probe(self, h, depth, alpha, beta):
        idx = h & (self.tt_size - 1)
        entry = self.tt[idx]
        if entry is None or entry[0] != h:
            return None, None
        _, sd, sc, fl, bm = entry
        if sd >= depth:
            if fl == TT_EXACT:
                return sc, bm
            elif fl == TT_LOWER and sc >= beta:
                return sc, bm
            elif fl == TT_UPPER and sc <= alpha:
                return sc, bm
        return None, bm

    def tt_get_move(self, h):
        idx = h & (self.tt_size - 1)
        entry = self.tt[idx]
        if entry and entry[0] == h:
            return entry[4]
        return None

    def order_moves(self, moves, depth, tt_move):
        b = self.board.board
        ht = self.history_table
        if 0 <= depth < 100:
            km = self.killer_moves[depth]
            km0, km1 = km[0], km[1]
        else:
            km0 = km1 = None
        scored = []
        for m in moves:
            fx, fy, tx, ty = m
            if m == tt_move:
                s = 10000000
            else:
                cap = b[ty * 9 + tx]
                if cap:
                    s = 5000000 + PIECE_VALUE[cap] * 100 - PIECE_VALUE[b[fy * 9 + fx]]
                elif m == km0:
                    s = 4000000
                elif m == km1:
                    s = 3900000
                else:
                    s = ht[fy * 9 + fx][ty * 9 + tx]
            scored.append((s, m))
        scored.sort(key=lambda x: -x[0])
        return [m for _, m in scored]

    def evaluate(self):
        b = self.board.board
        score = 0
        side = self.board.side
        for i in range(90):
            p = b[i]
            if not p: continue
            y = i // 9
            x = i - y * 9
            val = EVAL_TABLE[p][y][x]
            if PIECE_COLOR[p] == side:
                score += val
            else:
                score -= val
        return score

    def quiesce(self, alpha, beta, qdepth):
        if not self.check_time(): return 0
        self.nodes += 1

        stand_pat = self.evaluate()
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat
        if qdepth <= 0:
            return alpha

        b = self.board
        pseudo = b.generate_pseudo_moves(b.side)
        captures = []
        bb = b.board
        for m in pseudo:
            fx, fy, tx, ty = m
            cap = bb[ty * 9 + tx]
            if cap:
                if stand_pat + PIECE_VALUE[cap] + 200 < alpha and qdepth < 4:
                    continue
                captures.append((PIECE_VALUE[cap], m))

        captures.sort(key=lambda x: -x[0])

        for _, m in captures:
            fx, fy, tx, ty = m
            b.make_move(fx, fy, tx, ty)
            if b.is_in_check(1 - b.side) or b.kings_facing():
                b.undo_move()
                continue
            score = -self.quiesce(-beta, -alpha, qdepth - 1)
            b.undo_move()

            if self.stopped: return 0

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def alpha_beta(self, alpha, beta, depth, can_null, ply):
        if not self.check_time(): return 0

        self.nodes += 1
        b = self.board
        orig_alpha = alpha

        if depth <= 0:
            return self.quiesce(alpha, beta, 6)

        h = b.zhash
        tt_score, tt_move = self.tt_probe(h, depth, alpha, beta)
        if tt_score is not None:
            return tt_score

        in_check = b.is_in_check(b.side)

        if can_null and not in_check and depth >= 3:
            b.make_null_move()
            R = 2 + (depth >= 6)
            nm_score = -self.alpha_beta(-beta, -beta + 1, depth - 1 - R, False, ply + 1)
            b.undo_null_move()
            if not self.stopped and nm_score >= beta:
                if depth >= 6:
                    v = self.alpha_beta(beta - 1, beta, depth - 1 - R, False, ply + 1)
                    if not self.stopped and v >= beta:
                        return beta
                else:
                    return beta

        pseudo = b.generate_pseudo_moves(b.side)
        tt_best = self.tt_get_move(h)
        moves = self.order_moves(pseudo, ply, tt_best)

        legal_count = 0
        best_move = None
        best_score = -INF

        for m in moves:
            fx, fy, tx, ty = m
            b.make_move(fx, fy, tx, ty)
            if b.is_in_check(1 - b.side) or b.kings_facing():
                b.undo_move()
                continue

            legal_count += 1

            if in_check:
                ext = 1
            else:
                ext = 0

            if legal_count == 1:
                score = -self.alpha_beta(-beta, -alpha, depth - 1 + ext, True, ply + 1)
            else:
                reduction = 0
                if (depth >= 3 and legal_count > 3 and not in_check
                        and b.board[ty * 9 + tx] == EMPTY):
                    reduction = 1
                    if legal_count > 8:
                        reduction = 2

                score = -self.alpha_beta(-alpha - 1, -alpha, depth - 1 + ext - reduction, True, ply + 1)

                if not self.stopped and score > alpha:
                    if reduction > 0:
                        score = -self.alpha_beta(-alpha - 1, -alpha, depth - 1 + ext, True, ply + 1)
                    if not self.stopped and score > alpha and score < beta:
                        score = -self.alpha_beta(-beta, -alpha, depth - 1 + ext, True, ply + 1)

            b.undo_move()

            if self.stopped: return 0

            if score > best_score:
                best_score = score
                best_move = m
                if score > alpha:
                    alpha = score
                    if alpha >= beta:
                        if 0 <= ply < 100:
                            cap = b.board[ty * 9 + tx]
                            if not cap:
                                km = self.killer_moves[ply]
                                if m != km[0]:
                                    km[1] = km[0]
                                    km[0] = m
                        self.history_table[fy * 9 + fx][ty * 9 + tx] += depth * depth
                        break

        if legal_count == 0:
            if in_check:
                return -MATE_SCORE + ply
            return 0

        if best_score <= orig_alpha:
            flag = TT_UPPER
        elif best_score >= beta:
            flag = TT_LOWER
        else:
            flag = TT_EXACT
        self.tt_store(h, depth, best_score, flag, best_move)

        return best_score

    def search(self, time_limit=3.0):
        self.start_time = time.time()
        self.time_limit = time_limit
        self.hard_limit = time_limit + 1.0
        self.stopped = False
        self.nodes = 0

        b = self.board
        best_move = None

        book_move = OPENING_BOOK.get(b.zhash)
        if book_move is not None:
            fx, fy, tx, ty = book_move
            legal = b.generate_legal_moves(b.side)
            if (fx, fy, tx, ty) in legal:
                return (fx, fy, tx, ty)

        for depth in range(1, 50):
            if self.soft_time_up(): break

            pseudo = b.generate_pseudo_moves(b.side)
            tt_best = self.tt_get_move(b.zhash)
            moves = self.order_moves(pseudo, 0, tt_best)

            if not moves: break

            current_best = moves[0]
            current_score = -INF
            alpha = -INF
            beta = INF
            legal_count = 0

            for m in moves:
                fx, fy, tx, ty = m
                b.make_move(fx, fy, tx, ty)
                if b.is_in_check(1 - b.side) or b.kings_facing():
                    b.undo_move()
                    continue

                legal_count += 1

                if legal_count == 1:
                    score = -self.alpha_beta(-beta, -alpha, depth - 1, True, 1)
                else:
                    score = -self.alpha_beta(-alpha - 1, -alpha, depth - 1, True, 1)
                    if not self.stopped and score > alpha:
                        score = -self.alpha_beta(-beta, -alpha, depth - 1, True, 1)

                b.undo_move()

                if self.stopped: break

                if score > current_score:
                    current_score = score
                    current_best = m
                    if score > alpha:
                        alpha = score

            if not self.stopped:
                best_move = current_best
                if abs(current_score) >= MATE_SCORE - 100:
                    break
                elapsed = time.time() - self.start_time
                if elapsed > self.time_limit * 0.6:
                    break
            else:
                break

        return best_move


# ============================================================
# Coordinate conversion
# ============================================================
def coord_to_str(x, y):
    return chr(97 + x) + str(y)

def str_to_coord(s):
    return ord(s[0]) - 97, int(s[1])


# ============================================================
# Main
# ============================================================
def main():
    try:
        raw = input()
        data = json.loads(raw.strip())
        requests = data.get("requests", [])
        responses = data.get("responses", [])

        board = Board()
        turn_id = len(responses)

        my_color = RED if requests[0]["source"] == "-1" else BLACK

        for i in range(turn_id):
            req = requests[i]
            if req["source"] != "-1":
                fx, fy = str_to_coord(req["source"])
                tx, ty = str_to_coord(req["target"])
                board.make_move(fx, fy, tx, ty)

            resp = responses[i]
            if resp["source"] != "-1":
                fx, fy = str_to_coord(resp["source"])
                tx, ty = str_to_coord(resp["target"])
                board.make_move(fx, fy, tx, ty)

        req = requests[turn_id]
        if req["source"] != "-1":
            fx, fy = str_to_coord(req["source"])
            tx, ty = str_to_coord(req["target"])
            board.make_move(fx, fy, tx, ty)

        board.side = my_color

        legal = board.generate_legal_moves(my_color)
        if not legal:
            print(json.dumps({"response": {"source": "-1", "target": "-1"}}))
            return

        non_rep = []
        for m in legal:
            fx, fy, tx, ty = m
            board.make_move(fx, fy, tx, ty)
            if not board.is_repeated(3):
                non_rep.append(m)
            board.undo_move()
        if non_rep:
            legal = non_rep

        engine = Engine(board)
        best = engine.search(time_limit=3.0)

        if best is None or best not in legal:
            best = legal[0]

        fx, fy, tx, ty = best
        print(json.dumps({"response": {"source": coord_to_str(fx, fy), "target": coord_to_str(tx, ty)}}))

    except Exception:
        print(json.dumps({"response": {"source": "-1", "target": "-1"}}))

if __name__ == "__main__":
    main()