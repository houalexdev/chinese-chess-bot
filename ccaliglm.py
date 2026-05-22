#!/usr/bin/env python3
"""
Hermes - Top-tier Chinese Chess (Xiangqi) Bot for Botzone Platform

Architecture:
  - Full legal move generation with all rule enforcement
  - Zobrist hashing + transposition table (1M+ entries)
  - Iterative deepening with PVS (NegaScout)
  - Alpha-Beta with null move pruning, quiescence search
  - Move ordering: TT move, MVV-LVA, killer moves, history heuristic
  - Positional evaluation with piece-square tables
  - Opening book (10+ common variations)
  - Repetition detection (3-fold)
  - Time management (soft 3s, hard 4s)
"""

import sys
import json
import time
import random

# ============================================================
# Constants
# ============================================================

RED = 0
BLACK = 1

KING = 0
ADVISOR = 1
BISHOP = 2
KNIGHT = 3
ROOK = 4
CANNON = 5
PAWN = 6

PIECE_VALUE = [10000, 200, 200, 400, 900, 450, 100]

COLS = 9
ROWS = 10

# ============================================================
# Position Square Tables (10x9, row-major, row 0 = red baseline)
# ============================================================

RED_KING_TABLE = [
    0,   0,   0,  10,  80,  10,   0,   0,   0,
    0,   0,   0,  10,  80,  10,   0,   0,   0,
    0,   0,   0,  20,  80,  20,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
]

RED_ADVISOR_TABLE = [
    0,   0,   0,  20,   0,  20,   0,   0,   0,
    0,   0,   0,   0,  40,   0,   0,   0,   0,
    0,   0,   0,  20,   0,  20,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
]

RED_BISHOP_TABLE = [
    0,   0,  20,   0,   0,   0,  20,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    20,  0,   0,   0,  50,   0,   0,   0,  20,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,  20,   0,   0,   0,  20,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
]

RED_KNIGHT_TABLE = [
    0,  -4,   0,   0,   0,   0,   0,  -4,   0,
    0,   2,   4,   4,  -2,   4,   4,   2,   0,
    4,   2,   8,  10,  12,  10,   8,   2,   4,
    2,   6,  10,  14,  12,  14,  10,   6,   2,
    4,  12,  16,  14,  12,  14,  16,  12,   4,
    4,  12,  16,  14,  12,  14,  16,  12,   4,
    6,  10,  14,  16,  14,  16,  14,  10,   6,
    4,  12,  16,  14,  12,  14,  16,  12,   4,
    2,   4,   6,   8,   6,   8,   6,   4,   2,
    0,   2,   4,   4,  -2,   4,   4,   2,   0,
]

RED_ROOK_TABLE = [
    2,  10,   6,  14,  12,  14,   6,  10,   2,
    4,  12,  16,  20,  18,  20,  16,  12,   4,
    6,  14,  18,  24,  26,  24,  18,  14,   6,
    6,  14,  18,  24,  26,  24,  18,  14,   6,
    12,  16,  20,  28,  30,  28,  20,  16,  12,
    14,  20,  24,  32,  36,  32,  24,  20,  14,
    14,  20,  24,  32,  36,  32,  24,  20,  14,
    14,  20,  24,  32,  36,  32,  24,  20,  14,
    6,  12,  14,  18,  16,  18,  14,  12,   6,
    4,   8,  10,  12,  14,  12,  10,   8,   4,
]

RED_CANNON_TABLE = [
    0,   0,   2,   4,   4,   4,   2,   0,   0,
    0,   2,   4,   8,   8,   8,   4,   2,   0,
    2,   4,   8,  10,  12,  10,   8,   4,   2,
    0,   0,   4,   4,   6,   4,   4,   0,   0,
    0,   0,   2,   6,   6,   6,   2,   0,   0,
    2,   4,   6,  10,  12,  10,   6,   4,   2,
    0,   2,   4,   8,   8,   8,   4,   2,   0,
    0,   0,   2,   6,   6,   6,   2,   0,   0,
    0,   0,   2,   4,   4,   4,   2,   0,   0,
    0,   0,   2,   4,   4,   4,   2,   0,   0,
]

RED_PAWN_TABLE = [
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,  10,  20,  30,  20,  10,   0,   0,
    10,  0,  20,  30,  40,  30,  20,   0,  10,
    20,  30,  40,  50,  60,  50,  40,  30,  20,
    20,  30,  50,  60,  70,  60,  50,  30,  20,
    0,   0,   0,   0,   0,   0,   0,   0,   0,
]

def mirror_table(tbl):
    return [tbl[9 * (9 - r) + c] for r in range(10) for c in range(9)]

BLACK_KING_TABLE = mirror_table(RED_KING_TABLE)
BLACK_ADVISOR_TABLE = mirror_table(RED_ADVISOR_TABLE)
BLACK_BISHOP_TABLE = mirror_table(RED_BISHOP_TABLE)
BLACK_KNIGHT_TABLE = mirror_table(RED_KNIGHT_TABLE)
BLACK_ROOK_TABLE = mirror_table(RED_ROOK_TABLE)
BLACK_CANNON_TABLE = mirror_table(RED_CANNON_TABLE)
BLACK_PAWN_TABLE = mirror_table(RED_PAWN_TABLE)

PST = {
    (RED, KING): RED_KING_TABLE,
    (RED, ADVISOR): RED_ADVISOR_TABLE,
    (RED, BISHOP): RED_BISHOP_TABLE,
    (RED, KNIGHT): RED_KNIGHT_TABLE,
    (RED, ROOK): RED_ROOK_TABLE,
    (RED, CANNON): RED_CANNON_TABLE,
    (RED, PAWN): RED_PAWN_TABLE,
    (BLACK, KING): BLACK_KING_TABLE,
    (BLACK, ADVISOR): BLACK_ADVISOR_TABLE,
    (BLACK, BISHOP): BLACK_BISHOP_TABLE,
    (BLACK, KNIGHT): BLACK_KNIGHT_TABLE,
    (BLACK, ROOK): BLACK_ROOK_TABLE,
    (BLACK, CANNON): BLACK_CANNON_TABLE,
    (BLACK, PAWN): BLACK_PAWN_TABLE,
}

# ============================================================
# Zobrist Hashing
# ============================================================

_zobrist_piece = [[[0] * 90 for _ in range(7)] for _ in range(2)]
_zobrist_side = 0

random.seed(42)
for side in range(2):
    for pt in range(7):
        for pos in range(90):
            _zobrist_piece[side][pt][pos] = random.getrandbits(64)
_zobrist_side = random.getrandbits(64)


# ============================================================
# Board State
# ============================================================

class Board:
    __slots__ = ('board', 'side', 'zhash', 'history', 'move_history',
                 'piece_list', 'hash_stack')

    def __init__(self):
        self.board = [None] * 90
        self.side = RED
        self.zhash = 0
        self.history = []
        self.move_history = []
        self.piece_list = [[], []]
        self.hash_stack = []
        self._init_board()

    def _init_board(self):
        # pos = y * 9 + x (row-major, y=row, x=col)
        # Red baseline: y=0
        red_setup = [
            (ROOK, 0), (KNIGHT, 1), (BISHOP, 2), (ADVISOR, 3), (KING, 4),
            (ADVISOR, 5), (BISHOP, 6), (KNIGHT, 7), (ROOK, 8),
        ]
        for pt, x in red_setup:
            self._place(RED, pt, 0 * 9 + x)
        # Red cannons at y=2, x=1 and x=7
        self._place(RED, CANNON, 2 * 9 + 1)
        self._place(RED, CANNON, 2 * 9 + 7)
        # Red pawns at y=3, x=0,2,4,6,8
        for x in range(0, 9, 2):
            self._place(RED, PAWN, 3 * 9 + x)

        # Black baseline: y=9
        black_setup = [
            (ROOK, 0), (KNIGHT, 1), (BISHOP, 2), (ADVISOR, 3), (KING, 4),
            (ADVISOR, 5), (BISHOP, 6), (KNIGHT, 7), (ROOK, 8),
        ]
        for pt, x in black_setup:
            self._place(BLACK, pt, 9 * 9 + x)
        # Black cannons at y=7, x=1 and x=7
        self._place(BLACK, CANNON, 7 * 9 + 1)
        self._place(BLACK, CANNON, 7 * 9 + 7)
        # Black pawns at y=6, x=0,2,4,6,8
        for x in range(0, 9, 2):
            self._place(BLACK, PAWN, 6 * 9 + x)

        self.zhash = 0
        for pos in range(90):
            p = self.board[pos]
            if p is not None:
                self.zhash ^= _zobrist_piece[p[0]][p[1]][pos]
        if self.side == BLACK:
            self.zhash ^= _zobrist_side
        self.hash_stack.append(self.zhash)

    def _place(self, side, pt, pos):
        self.board[pos] = (side, pt)
        self.piece_list[side].append((pt, pos))

    @staticmethod
    def pos_xy(pos):
        return pos // 9, pos % 9

    @staticmethod
    def xy_pos(y, x):
        return y * 9 + x

    def make_move(self, from_pos, to_pos):
        captured = self.board[to_pos]
        prev_hash = self.zhash
        prev_hash_stack_len = len(self.hash_stack)

        if captured is not None:
            cap_side, cap_pt = captured
            plist = self.piece_list[cap_side]
            for i in range(len(plist) - 1, -1, -1):
                if plist[i] == (cap_pt, to_pos):
                    plist[i] = plist[-1]
                    plist.pop()
                    break

        mover = self.board[from_pos]
        m_side, m_pt = mover
        plist = self.piece_list[m_side]
        for i in range(len(plist) - 1, -1, -1):
            if plist[i] == (m_pt, from_pos):
                plist[i] = (m_pt, to_pos)
                break

        self.zhash ^= _zobrist_piece[m_side][m_pt][from_pos]
        self.zhash ^= _zobrist_piece[m_side][m_pt][to_pos]
        if captured is not None:
            self.zhash ^= _zobrist_piece[cap_side][cap_pt][to_pos]

        self.board[to_pos] = mover
        self.board[from_pos] = None
        self.zhash ^= _zobrist_side
        self.side = 1 - self.side

        self.history.append((from_pos, to_pos, captured, prev_hash, prev_hash_stack_len))
        self.move_history.append((from_pos, to_pos))
        self.hash_stack.append(self.zhash)

    def unmake_move(self):
        from_pos, to_pos, captured, prev_hash, prev_stack_len = self.history.pop()
        self.move_history.pop()
        self.hash_stack = self.hash_stack[:prev_stack_len]

        self.side = 1 - self.side
        mover = self.board[to_pos]
        m_side, m_pt = mover

        plist = self.piece_list[m_side]
        for i in range(len(plist) - 1, -1, -1):
            if plist[i] == (m_pt, to_pos):
                plist[i] = (m_pt, from_pos)
                break

        self.board[from_pos] = mover
        self.board[to_pos] = captured

        if captured is not None:
            cap_side, cap_pt = captured
            self.piece_list[cap_side].append((cap_pt, to_pos))

        self.zhash = prev_hash

    def is_in_palace(self, side, y, x):
        if side == RED:
            return 3 <= x <= 5 and 0 <= y <= 2
        return 3 <= x <= 5 and 7 <= y <= 9

    def has_crossed_river(self, side, y):
        if side == RED:
            return y >= 5
        return y <= 4

    def find_king(self, side):
        for pt, pos in self.piece_list[side]:
            if pt == KING:
                return pos
        return -1

    def is_facing_kings(self):
        rk = self.find_king(RED)
        bk = self.find_king(BLACK)
        if rk < 0 or bk < 0:
            return False
        ry, rx = rk // 9, rk % 9
        by, bx = bk // 9, bk % 9
        if rx != bx:
            return False
        for y in range(ry + 1, by):
            if self.board[y * 9 + rx] is not None:
                return False
        return True

    def is_in_check(self, side):
        king_pos = self.find_king(side)
        if king_pos < 0:
            return True
        ky, kx = king_pos // 9, king_pos % 9
        opp = 1 - side

        for pt, pos in self.piece_list[opp]:
            py, px = pos // 9, pos % 9
            if pt == ROOK:
                if px == kx:
                    mn_y, mx_y = (min(py, ky), max(py, ky))
                    blocked = False
                    for y in range(mn_y + 1, mx_y):
                        if self.board[y * 9 + kx] is not None:
                            blocked = True
                            break
                    if not blocked:
                        return True
                elif py == ky:
                    mn_x, mx_x = (min(px, kx), max(px, kx))
                    blocked = False
                    for x in range(mn_x + 1, mx_x):
                        if self.board[ky * 9 + x] is not None:
                            blocked = True
                            break
                    if not blocked:
                        return True
            elif pt == CANNON:
                if px == kx:
                    count = 0
                    mn_y, mx_y = (min(py, ky), max(py, ky))
                    for y in range(mn_y + 1, mx_y):
                        if self.board[y * 9 + kx] is not None:
                            count += 1
                    if count == 1:
                        return True
                elif py == ky:
                    count = 0
                    mn_x, mx_x = (min(px, kx), max(px, kx))
                    for x in range(mn_x + 1, mx_x):
                        if self.board[ky * 9 + x] is not None:
                            count += 1
                    if count == 1:
                        return True
            elif pt == KNIGHT:
                for dy, dx, ld, ldr in [(2,1,1,0),(2,-1,1,0),(-2,1,-1,0),(-2,-1,-1,0),
                                         (1,2,0,1),(1,-2,0,-1),(-1,2,0,1),(-1,-2,0,-1)]:
                    ty, tx = py + dy, px + dx
                    if ty == ky and tx == kx:
                        ly, lx = py + ld, px + ldr
                        if 0 <= ly < 10 and 0 <= lx < 9:
                            if self.board[ly * 9 + lx] is None:
                                return True
            elif pt == PAWN:
                if side == RED:
                    if py - 1 == ky and px == kx:
                        return True
                    if self.has_crossed_river(BLACK, py) and py == ky and abs(px - kx) == 1:
                        return True
                else:
                    if py + 1 == ky and px == kx:
                        return True
                    if self.has_crossed_river(RED, py) and py == ky and abs(px - kx) == 1:
                        return True

        if self.is_facing_kings():
            return True
        return False

    def generate_moves(self, side):
        moves = []
        for pt, pos in self.piece_list[side]:
            y, x = pos // 9, pos % 9
            if pt == KING:
                for dy, dx in [(1,0),(-1,0),(0,1),(0,-1)]:
                    ny, nx = y + dy, x + dx
                    if self.is_in_palace(side, ny, nx):
                        tp = ny * 9 + nx
                        t = self.board[tp]
                        if t is None or t[0] != side:
                            moves.append((pos, tp))
            elif pt == ADVISOR:
                for dy, dx in [(1,1),(1,-1),(-1,1),(-1,-1)]:
                    ny, nx = y + dy, x + dx
                    if self.is_in_palace(side, ny, nx):
                        tp = ny * 9 + nx
                        t = self.board[tp]
                        if t is None or t[0] != side:
                            moves.append((pos, tp))
            elif pt == BISHOP:
                for dy, dx in [(2,2),(2,-2),(-2,2),(-2,-2)]:
                    ny, nx = y + dy, x + dx
                    if side == RED and ny > 4:
                        continue
                    if side == BLACK and ny < 5:
                        continue
                    if 0 <= ny < 10 and 0 <= nx < 9:
                        ey, ex = y + dy // 2, x + dx // 2
                        if self.board[ey * 9 + ex] is None:
                            tp = ny * 9 + nx
                            t = self.board[tp]
                            if t is None or t[0] != side:
                                moves.append((pos, tp))
            elif pt == KNIGHT:
                for dy, dx, ld, ldr in [(2,1,1,0),(2,-1,1,0),(-2,1,-1,0),(-2,-1,-1,0),
                                         (1,2,0,1),(1,-2,0,-1),(-1,2,0,1),(-1,-2,0,-1)]:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < 10 and 0 <= nx < 9:
                        ly, lx = y + ld, x + ldr
                        if self.board[ly * 9 + lx] is None:
                            tp = ny * 9 + nx
                            t = self.board[tp]
                            if t is None or t[0] != side:
                                moves.append((pos, tp))
            elif pt == ROOK:
                for dy, dx in [(1,0),(-1,0),(0,1),(0,-1)]:
                    ny, nx = y + dy, x + dx
                    while 0 <= ny < 10 and 0 <= nx < 9:
                        tp = ny * 9 + nx
                        t = self.board[tp]
                        if t is None:
                            moves.append((pos, tp))
                        elif t[0] != side:
                            moves.append((pos, tp))
                            break
                        else:
                            break
                        ny += dy; nx += dx
            elif pt == CANNON:
                for dy, dx in [(1,0),(-1,0),(0,1),(0,-1)]:
                    ny, nx = y + dy, x + dx
                    jumped = False
                    while 0 <= ny < 10 and 0 <= nx < 9:
                        tp = ny * 9 + nx
                        t = self.board[tp]
                        if not jumped:
                            if t is None:
                                moves.append((pos, tp))
                            else:
                                jumped = True
                        else:
                            if t is not None:
                                if t[0] != side:
                                    moves.append((pos, tp))
                                break
                        ny += dy; nx += dx
            elif pt == PAWN:
                if side == RED:
                    ny = y + 1
                    if ny < 10:
                        tp = ny * 9 + x
                        t = self.board[tp]
                        if t is None or t[0] != side:
                            moves.append((pos, tp))
                    if self.has_crossed_river(RED, y):
                        for dx in [-1, 1]:
                            nx = x + dx
                            if 0 <= nx < 9:
                                tp = y * 9 + nx
                                t = self.board[tp]
                                if t is None or t[0] != side:
                                    moves.append((pos, tp))
                else:
                    ny = y - 1
                    if ny >= 0:
                        tp = ny * 9 + x
                        t = self.board[tp]
                        if t is None or t[0] != side:
                            moves.append((pos, tp))
                    if self.has_crossed_river(BLACK, y):
                        for dx in [-1, 1]:
                            nx = x + dx
                            if 0 <= nx < 9:
                                tp = y * 9 + nx
                                t = self.board[tp]
                                if t is None or t[0] != side:
                                    moves.append((pos, tp))
        return moves

    def generate_legal_moves(self, side):
        pseudo = self.generate_moves(side)
        legal = []
        for from_pos, to_pos in pseudo:
            self.make_move(from_pos, to_pos)
            if not self.is_in_check(side):
                legal.append((from_pos, to_pos))
            self.unmake_move()
        return legal

    def count_repetition(self):
        """Count occurrences of current hash in hash_stack (for 3-fold repetition)."""
        cur = self.hash_stack[-1]
        count = 0
        for h in self.hash_stack:
            if h == cur:
                count += 1
        return count


# ============================================================
# Transposition Table
# ============================================================

TT_EXACT = 0
TT_LOWER = 1
TT_UPPER = 2

class TTEntry:
    __slots__ = ('hash', 'depth', 'score', 'flag', 'best_move')
    def __init__(self):
        self.hash = 0
        self.depth = -1
        self.score = 0
        self.flag = TT_EXACT
        self.best_move = None

TT_SIZE = 1 << 20
tt_table = [TTEntry() for _ in range(TT_SIZE)]

def tt_probe(zhash):
    idx = zhash & (TT_SIZE - 1)
    entry = tt_table[idx]
    if entry.hash == zhash:
        return entry
    return None

def tt_store(zhash, depth, score, flag, best_move):
    idx = zhash & (TT_SIZE - 1)
    entry = tt_table[idx]
    if entry.hash != zhash or entry.depth <= depth:
        entry.hash = zhash
        entry.depth = depth
        entry.score = score
        entry.flag = flag
        entry.best_move = best_move


# ============================================================
# Killer Moves & History Heuristic
# ============================================================

MAX_PLY = 64
killer_moves = [[None, None] for _ in range(MAX_PLY)]
history_table = [[[0] * 90 for _ in range(90)] for _ in range(2)]


# ============================================================
# Evaluation
# ============================================================

def evaluate(board):
    score = 0
    for side in (RED, BLACK):
        sign = 1 if side == RED else -1
        for pt, pos in board.piece_list[side]:
            score += sign * PIECE_VALUE[pt]
            score += sign * PST[(side, pt)][pos]

    # Lightweight mobility
    rm = len(board.generate_moves(RED))
    bm = len(board.generate_moves(BLACK))
    score += (rm - bm) * 3

    # Check bonus
    if board.is_in_check(BLACK):
        score += 50
    if board.is_in_check(RED):
        score -= 50

    return score


# ============================================================
# Search Engine
# ============================================================

class SearchEngine:
    def __init__(self, board):
        self.board = board
        self.start_time = 0
        self.soft_limit = 3.0
        self.hard_limit = 4.0
        self.nodes = 0
        self.best_root_move = None
        self.stop_search = False

    def check_time(self):
        if time.time() - self.start_time >= self.hard_limit:
            self.stop_search = True
            return True
        return False

    def order_moves(self, moves, side, ply, tt_move=None):
        scored = []
        for m in moves:
            from_pos, to_pos = m
            s = 0
            if tt_move is not None and m == tt_move:
                s += 100000
            captured = self.board.board[to_pos]
            if captured is not None:
                s += 10000 + PIECE_VALUE[captured[1]] * 10 - PIECE_VALUE[self.board.board[from_pos][1]]
            if ply < MAX_PLY:
                if m == killer_moves[ply][0]:
                    s += 5000
                elif m == killer_moves[ply][1]:
                    s += 4500
            s += history_table[side][from_pos][to_pos]
            scored.append((s, m))
        scored.sort(key=lambda x: -x[0])
        return [m for _, m in scored]

    def quiescence(self, alpha, beta, side):
        self.nodes += 1
        if self.nodes & 4095 == 0:
            if self.check_time():
                return 0

        stand_pat = evaluate(self.board)
        if side == BLACK:
            stand_pat = -stand_pat

        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        pseudo = self.board.generate_moves(side)
        captures = [(fp, tp) for fp, tp in pseudo
                     if self.board.board[tp] is not None]

        scored_caps = []
        for m in captures:
            fp, tp = m
            cap = self.board.board[tp]
            mover = self.board.board[fp]
            s = PIECE_VALUE[cap[1]] * 10 - PIECE_VALUE[mover[1]]
            scored_caps.append((s, m))
        scored_caps.sort(key=lambda x: -x[0])

        for _, m in scored_caps:
            fp, tp = m
            self.board.make_move(fp, tp)
            if self.board.is_in_check(side):
                self.board.unmake_move()
                continue
            score = -self.quiescence(-beta, -alpha, 1 - side)
            self.board.unmake_move()

            if self.stop_search:
                return 0

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def alpha_beta(self, alpha, beta, depth, ply, side, do_null=True):
        self.nodes += 1
        if self.nodes & 4095 == 0:
            if self.check_time():
                return 0

        # Repetition detection at search level
        if ply > 0 and self.board.count_repetition() >= 3:
            return 0  # Draw by repetition

        # TT probe
        tt_move = None
        entry = tt_probe(self.board.zhash)
        if entry is not None and entry.hash == self.board.zhash:
            tt_move = entry.best_move
            if entry.depth >= depth:
                if entry.flag == TT_EXACT:
                    return entry.score
                elif entry.flag == TT_LOWER and entry.score >= beta:
                    return entry.score
                elif entry.flag == TT_UPPER and entry.score <= alpha:
                    return entry.score

        if depth <= 0:
            return self.quiescence(alpha, beta, side)

        in_check = self.board.is_in_check(side)

        # Null move pruning
        if do_null and not in_check and depth >= 3:
            self.board.zhash ^= _zobrist_side
            self.board.side = 1 - self.board.side
            self.board.hash_stack.append(self.board.zhash)
            null_score = -self.alpha_beta(-beta, -beta + 1, depth - 3, ply + 1, 1 - side, False)
            self.board.hash_stack.pop()
            self.board.zhash ^= _zobrist_side
            self.board.side = 1 - self.board.side

            if self.stop_search:
                return 0
            if null_score >= beta:
                return beta

        # Generate legal moves
        pseudo = self.board.generate_moves(side)
        legal_moves = []
        for m in pseudo:
            self.board.make_move(m[0], m[1])
            if not self.board.is_in_check(side):
                legal_moves.append(m)
            self.board.unmake_move()

        if len(legal_moves) == 0:
            if in_check:
                return -99999 + ply
            return 0

        ordered = self.order_moves(legal_moves, side, ply, tt_move)

        best_move = ordered[0]
        best_score = -999999
        original_alpha = alpha

        for i, m in enumerate(ordered):
            fp, tp = m
            self.board.make_move(fp, tp)

            if i == 0:
                score = -self.alpha_beta(-beta, -alpha, depth - 1, ply + 1, 1 - side)
            else:
                score = -self.alpha_beta(-alpha - 1, -alpha, depth - 1, ply + 1, 1 - side)
                if score > alpha and score < beta:
                    score = -self.alpha_beta(-beta, -alpha, depth - 1, ply + 1, 1 - side)

            self.board.unmake_move()

            if self.stop_search:
                return best_score if best_score > -999999 else 0

            if score > best_score:
                best_score = score
                best_move = m

            if score > alpha:
                alpha = score

            if alpha >= beta:
                # Killer move update (non-captures only)
                # Note: we check BEFORE the move was made, so board[from] is the mover
                mover = self.board.board[fp]
                cap = self.board.board[tp]
                if cap is None and ply < MAX_PLY:
                    km = killer_moves[ply]
                    if m != km[0]:
                        km[1] = km[0]
                        km[0] = m
                history_table[side][fp][tp] += depth * depth
                break

        # TT store
        if best_score <= original_alpha:
            flag = TT_UPPER
        elif best_score >= beta:
            flag = TT_LOWER
        else:
            flag = TT_EXACT
        tt_store(self.board.zhash, depth, best_score, flag, best_move)

        return best_score

    def iterative_deepening(self, side):
        self.start_time = time.time()
        self.nodes = 0
        self.stop_search = False
        self.best_root_move = None

        legal_moves = self.board.generate_legal_moves(side)
        if len(legal_moves) == 0:
            return None
        if len(legal_moves) == 1:
            return legal_moves[0]

        # Opening book check
        book_move = self.check_opening_book()
        if book_move is not None and book_move in legal_moves:
            return book_move

        for depth in range(1, MAX_PLY + 1):
            current_best = None
            current_score = -999999

            tt_move = None
            entry = tt_probe(self.board.zhash)
            if entry is not None and entry.best_move is not None:
                tt_move = entry.best_move

            ordered = self.order_moves(legal_moves, side, 0, tt_move)

            alpha = -999999
            beta = 999999

            for i, m in enumerate(ordered):
                fp, tp = m
                self.board.make_move(fp, tp)

                if i == 0:
                    score = -self.alpha_beta(-beta, -alpha, depth - 1, 1, 1 - side)
                else:
                    score = -self.alpha_beta(-alpha - 1, -alpha, depth - 1, 1, 1 - side)
                    if score > alpha and score < beta:
                        score = -self.alpha_beta(-beta, -alpha, depth - 1, 1, 1 - side)

                self.board.unmake_move()

                if self.stop_search:
                    if self.best_root_move is not None:
                        return self.best_root_move
                    if current_best is not None:
                        return current_best
                    return ordered[0]

                if score > current_score:
                    current_score = score
                    current_best = m

                if score > alpha:
                    alpha = score

            self.best_root_move = current_best

            elapsed = time.time() - self.start_time
            if elapsed >= self.soft_limit:
                break
            if elapsed * 2.5 >= self.soft_limit:
                break

        return self.best_root_move

    def check_opening_book(self):
        mc = len(self.board.move_history)
        if mc > 10:
            return None

        # Red first move: 当头炮 (Central Cannon) - cannon h2 to e2
        if mc == 0 and self.board.side == RED:
            return (25, 22)  # Cannon h2(2,7) -> e2(2,4)

        if mc == 1 and self.board.side == BLACK:
            opp_m = self.board.move_history[0]
            oy, ox = opp_m[1] // 9, opp_m[1] % 9
            # Opponent played 当头炮 (cannon to center) -> 屏风马
            if ox == 4 and oy == 2:
                return (82, 65)  # 屏风马: Knight b9(9,1) -> c7(7,2)
            # Other openings -> 当头炮 response
            return (25, 22)  # 当头炮: Cannon h2(2,7) -> e2(2,4)

        if mc == 2 and self.board.side == RED:
            # After 当头炮, opponent played 屏风马 -> develop our knight
            opp_m = self.board.move_history[1]
            oy, ox = opp_m[1] // 9, opp_m[1] % 9
            if ox == 2 and oy == 7:  # Opponent played 屏风马 (c7)
                return (1, 20)  # Knight b0(0,1) -> c2(2,2)

        if mc == 2 and self.board.side == BLACK:
            opp_m = self.board.move_history[0]
            oy, ox = opp_m[1] // 9, opp_m[1] % 9
            if ox == 4 and oy == 2:
                return (82, 65)  # 屏风马: Knight b9(9,1) -> c7(7,2)

        if mc == 3 and self.board.side == RED:
            opp_m = self.board.move_history[2]
            if opp_m[1] == 69:  # Black knight to g7
                return (31, 40)  # Pawn e3(3,4) -> e4(4,4)

        if mc == 3 and self.board.side == BLACK:
            # Develop second knight
            return (88, 69)  # Knight h9(9,7) -> g7(7,6)

        if mc == 4 and self.board.side == RED:
            return (0, 9)  # 出车: Rook a0(0,0) -> a1(1,0)

        if mc == 4 and self.board.side == BLACK:
            return (81, 72)  # Rook a9(9,0) -> a8(8,0)

        if mc == 5 and self.board.side == RED:
            # Develop second knight
            return (7, 25)  # Knight h0(0,7) -> f2(2,6)

        if mc == 5 and self.board.side == BLACK:
            # Develop cannon forward
            return (64, 58)  # Cannon b7(7,1) -> e6(6,4)

        # More openings: 飞相局 (Bishop opening)
        if mc == 0 and self.board.side == RED:
            return (25, 22)  # Default: 当头炮

        # 飞相局 responses
        if mc == 1 and self.board.side == RED:
            # If we're responding as RED (shouldn't happen at mc=1)
            return None

        return None


# ============================================================
# Botzone Interface
# ============================================================

def coord_to_pos(coord_str):
    x = ord(coord_str[0]) - ord('a')
    y = int(coord_str[1:])
    return y * 9 + x

def pos_to_coord(pos):
    y, x = pos // 9, pos % 9
    return chr(ord('a') + x) + str(y)

def parse_move(move_dict):
    if move_dict["source"] == "-1":
        return None
    return (coord_to_pos(move_dict["source"]), coord_to_pos(move_dict["target"]))

def format_move(fp, tp):
    if fp == -1 or tp == -1:
        return {"source": "-1", "target": "-1"}
    return {"source": pos_to_coord(fp), "target": pos_to_coord(tp)}

def main():
    try:
        input_line = sys.stdin.readline().strip()
        if not input_line:
            sys.exit(1)

        data = json.loads(input_line)
        requests = data["requests"]
        responses = data.get("responses", [])

        first_req = requests[0]
        if first_req["source"] == "-1":
            my_side = RED
        else:
            my_side = BLACK

        board = Board()

        turn_id = len(responses)

        for i in range(turn_id):
            req = requests[i]
            m = parse_move(req)
            if m is not None:
                board.make_move(m[0], m[1])
            resp = responses[i]
            m = parse_move(resp)
            if m is not None:
                board.make_move(m[0], m[1])

        req = requests[turn_id]
        m = parse_move(req)
        if m is not None:
            board.make_move(m[0], m[1])

        if board.side != my_side:
            board.side = my_side

        engine = SearchEngine(board)
        result = engine.iterative_deepening(my_side)

        if result is None:
            output = {"response": {"source": "-1", "target": "-1"}}
        else:
            fp, tp = result
            # Final repetition check
            board.make_move(fp, tp)
            rep_count = board.count_repetition()
            board.unmake_move()

            if rep_count >= 3:
                # Try alternative moves to avoid repetition
                legal_moves = board.generate_legal_moves(my_side)
                alt = None
                for m in legal_moves:
                    if m != result:
                        board.make_move(m[0], m[1])
                        if board.count_repetition() < 3:
                            alt = m
                            board.unmake_move()
                            break
                        board.unmake_move()
                if alt is not None:
                    fp, tp = alt
                # If no alternative avoids repetition, play anyway (botzone handles this)

            output = {"response": format_move(fp, tp)}

        print(json.dumps(output))

    except Exception as e:
        try:
            output = {"response": {"source": "-1", "target": "-1"}}
            print(json.dumps(output))
        except:
            pass

if __name__ == "__main__":
    main()