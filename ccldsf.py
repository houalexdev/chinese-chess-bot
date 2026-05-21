#!/usr/bin/env python3
"""
Botzone Chinese Chess (Xiangqi) Bot
====================================
Professional-grade AI using:
  - Iterative Deepening + PVS/NegaScout
  - Transposition Table (Zobrist hashing)
  - MVV-LVA + Killer + History move ordering
  - Null Move Pruning + Quiescence Search
  - Repetition detection (long check / long chase)
  - Time management with soft/hard limits
  - Opening book
"""

import sys
import json
import math
import random
import time

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EMPTY = 0

# Piece types (absolute values)
KING, ADVISOR, ELEPHANT, HORSE, ROOK, CANNON, PAWN = range(1, 8)

# Side
RED = 1
BLACK = -1

# Board dimensions
ROWS = 10
COLS = 9

# Value of pieces for evaluation
PIECE_VALUE = {
    KING: 10000,
    ROOK: 900,
    CANNON: 450,
    HORSE: 400,
    ADVISOR: 200,
    ELEPHANT: 200,
    PAWN: 100,
}

# MVV-LVA victim scores
MVV_SCORE = {KING: 10000, ROOK: 5000, CANNON: 3000, HORSE: 2800, ADVISOR: 1500, ELEPHANT: 1500, PAWN: 1000}

# ---------------------------------------------------------------------------
# Positional tables (10x9, indexed by [y][x] for RED)
# Black's tables are mirrored vertically.
# ---------------------------------------------------------------------------

POS_KING = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 1, 1, 1, 0, 0, 0],
    [0, 0, 0, 2, 2, 2, 0, 0, 0],
]

POS_ADVISOR = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 20, 0, 20, 0, 0, 0],
    [0, 0, 0, 0, 23, 0, 0, 0, 0],
    [0, 0, 0, 20, 0, 20, 0, 0, 0],
]

POS_ELEPHANT = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 20, 0, 0, 0, 20, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
]

POS_HORSE = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 4, 8, 8, 12, 8, 8, 4, 0],
    [4, 12, 16, 14, 12, 14, 16, 12, 4],
    [4, 8, 12, 16, 12, 16, 12, 8, 4],
]

POS_ROOK = [
    [14, 14, 14, 16, 18, 16, 14, 14, 14],
    [16, 18, 18, 20, 22, 20, 18, 18, 16],
    [14, 16, 14, 18, 20, 18, 14, 16, 14],
    [12, 14, 12, 14, 16, 14, 12, 14, 12],
    [10, 12, 10, 12, 14, 12, 10, 12, 10],
    [8, 10, 8, 10, 12, 10, 8, 10, 8],
    [6, 8, 6, 8, 10, 8, 6, 8, 6],
    [4, 6, 4, 6, 8, 6, 4, 6, 4],
    [2, 4, 2, 4, 6, 4, 2, 4, 2],
    [0, 2, 0, 2, 4, 2, 0, 2, 0],
]

POS_CANNON = [
    [6, 8, 6, 8, 8, 8, 6, 8, 6],
    [8, 10, 8, 10, 10, 10, 8, 10, 8],
    [6, 8, 6, 8, 12, 8, 6, 8, 6],
    [4, 6, 4, 6, 8, 6, 4, 6, 4],
    [2, 4, 2, 4, 6, 4, 2, 4, 2],
    [2, 4, 2, 4, 6, 4, 2, 4, 2],
    [0, 2, 0, 2, 4, 2, 0, 2, 0],
    [0, 2, 0, 2, 4, 2, 0, 2, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
]

POS_PAWN = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [2, 4, 6, 10, 12, 10, 6, 4, 2],
    [2, 4, 6, 10, 12, 10, 6, 4, 2],
    [4, 6, 8, 12, 14, 12, 8, 6, 4],
    [6, 8, 10, 14, 16, 14, 10, 8, 6],
    [8, 10, 12, 16, 18, 16, 12, 10, 8],
    [10, 12, 14, 18, 20, 18, 14, 12, 10],
]

POS_TABLE = {
    KING: POS_KING,
    ADVISOR: POS_ADVISOR,
    ELEPHANT: POS_ELEPHANT,
    HORSE: POS_HORSE,
    ROOK: POS_ROOK,
    CANNON: POS_CANNON,
    PAWN: POS_PAWN,
}

# ---------------------------------------------------------------------------
# Zobrist hashing
# ---------------------------------------------------------------------------

ZOBRIST_TABLE = [[[random.getrandbits(64) for _ in range(COLS)] for _ in range(ROWS)] for _ in range(8)]
ZOBRIST_SIDE = random.getrandbits(64)

# ---------------------------------------------------------------------------
# Move representation (packed 32-bit int)
# ---------------------------------------------------------------------------

def pack_move(src_x, src_y, dst_x, dst_y):
    return (src_x << 24) | (src_y << 20) | (dst_x << 16) | (dst_y << 12)


def unpack_move(move):
    src_x = (move >> 24) & 0xF
    src_y = (move >> 20) & 0xF
    dst_x = (move >> 16) & 0xF
    dst_y = (move >> 12) & 0xF
    return src_x, src_y, dst_x, dst_y


# ---------------------------------------------------------------------------
# Transposition Table
# ---------------------------------------------------------------------------

TT_EXACT = 0
TT_ALPHA = 1
TT_BETA = 2

TT_SIZE = 1 << 20
TT_MASK = TT_SIZE - 1


class TTEntry:
    __slots__ = ('hash', 'depth', 'flag', 'score', 'best_move', 'age')

    def __init__(self):
        self.hash = 0
        self.depth = 0
        self.flag = TT_EXACT
        self.score = 0
        self.best_move = 0
        self.age = 0


class TranspositionTable:
    def __init__(self):
        self.entries = [TTEntry() for _ in range(TT_SIZE)]
        self.age = 0

    def new_search(self):
        self.age += 1

    def probe(self, hash_val, depth, alpha, beta):
        entry = self.entries[hash_val & TT_MASK]
        if entry.hash == hash_val:
            if entry.depth >= depth:
                if entry.flag == TT_EXACT:
                    return entry.score, entry.best_move
                if entry.flag == TT_ALPHA and entry.score <= alpha:
                    return entry.score, entry.best_move
                if entry.flag == TT_BETA and entry.score >= beta:
                    return entry.score, entry.best_move
            return None, entry.best_move
        return None, 0

    def store(self, hash_val, depth, flag, score, best_move):
        idx = hash_val & TT_MASK
        entry = self.entries[idx]
        if entry.hash != hash_val or depth >= entry.depth or self.age - entry.age > 2:
            entry.hash = hash_val
            entry.depth = depth
            entry.flag = flag
            entry.score = score
            entry.best_move = best_move
            entry.age = self.age


# ---------------------------------------------------------------------------
# Board class
# ---------------------------------------------------------------------------

class Board:
    """Represents a Chinese Chess board."""

    __slots__ = ('board', 'pieces', 'hash_val', 'move_history',
                 'killer_moves', 'history_heuristic',
                 'stm', 'king_pos')

    def __init__(self):
        self.board = [[EMPTY] * COLS for _ in range(ROWS)]
        self.pieces = {RED: [], BLACK: []}
        self.hash_val = 0
        self.move_history = []
        self.stm = RED
        self.king_pos = {RED: None, BLACK: None}

        # Per-search state (reset each search)
        self.killer_moves = {}
        self.history_heuristic = {}

    def setup_initial(self):
        """Set up initial board position."""
        for y in range(ROWS):
            for x in range(COLS):
                self.board[y][x] = EMPTY
        self.pieces = {RED: [], BLACK: []}
        self.hash_val = 0
        self.king_pos = {RED: None, BLACK: None}

        red_back = [ROOK, HORSE, ELEPHANT, ADVISOR, KING, ADVISOR, ELEPHANT, HORSE, ROOK]
        for x, p in enumerate(red_back):
            self._set_piece(x, 0, RED, p)
        self._set_piece(1, 2, RED, CANNON)
        self._set_piece(7, 2, RED, CANNON)
        for x in range(0, 9, 2):
            self._set_piece(x, 3, RED, PAWN)

        for x, p in enumerate(red_back):
            self._set_piece(x, 9, BLACK, p)
        self._set_piece(1, 7, BLACK, CANNON)
        self._set_piece(7, 7, BLACK, CANNON)
        for x in range(0, 9, 2):
            self._set_piece(x, 6, BLACK, PAWN)

        self.stm = RED
        self._rehash_side()

    def reset_search_state(self):
        self.killer_moves = {}
        self.history_heuristic = {}

    def _set_piece(self, x, y, side, ptype):
        val = ptype * side
        self.board[y][x] = val
        self.pieces[side].append((x, y, ptype))
        if ptype == KING:
            self.king_pos[side] = (x, y)

    def _hash_piece(self, x, y, ptype):
        self.hash_val ^= ZOBRIST_TABLE[ptype][y][x]

    def _rehash_side(self):
        if self.stm == BLACK:
            self.hash_val ^= ZOBRIST_SIDE

    def piece_at(self, x, y):
        return self.board[y][x]

    def get_side(self, x, y):
        val = self.board[y][x]
        if val > 0:
            return RED
        if val < 0:
            return BLACK
        return 0

    def get_type(self, x, y):
        return abs(self.board[y][x])

    def in_bounds(self, x, y):
        return 0 <= x < COLS and 0 <= y < ROWS

    def in_palace(self, x, y, side):
        if x < 3 or x > 5:
            return False
        if side == RED:
            return 0 <= y <= 2
        else:
            return 7 <= y <= 9

    def on_own_side(self, y, side):
        if side == RED:
            return y <= 4
        else:
            return y >= 5

    def crossed_river(self, y, side):
        if side == RED:
            return y >= 5
        else:
            return y <= 4

    def make_move(self, move):
        """Apply a move, return captured piece for undo."""
        src_x, src_y, dst_x, dst_y = unpack_move(move)
        captured = self.board[dst_y][dst_x]
        ptype = self.get_type(src_x, src_y)
        side = self.get_side(src_x, src_y)

        old_hash = self.hash_val

        # Remove from source
        self._hash_piece(src_x, src_y, ptype)
        self.board[src_y][src_x] = EMPTY
        self.pieces[side].remove((src_x, src_y, ptype))

        # Remove captured piece
        if captured != EMPTY:
            ctype = abs(captured)
            cside = RED if captured > 0 else BLACK
            self._hash_piece(dst_x, dst_y, ctype)
            self.pieces[cside].remove((dst_x, dst_y, ctype))

        # Place at destination
        self._hash_piece(dst_x, dst_y, ptype)
        self.board[dst_y][dst_x] = side * ptype
        self.pieces[side].append((dst_x, dst_y, ptype))

        if ptype == KING:
            self.king_pos[side] = (dst_x, dst_y)

        self.hash_val ^= ZOBRIST_SIDE
        self.stm = -side

        self.move_history.append((move, captured, old_hash))

        return captured

    def unmake_move(self):
        """Undo last move."""
        move, captured, old_hash = self.move_history.pop()
        src_x, src_y, dst_x, dst_y = unpack_move(move)
        val = self.board[dst_y][dst_x]
        ptype = abs(val)
        mover_side = RED if val > 0 else BLACK

        self.board[dst_y][dst_x] = EMPTY
        self.pieces[mover_side].remove((dst_x, dst_y, ptype))

        self.board[src_y][src_x] = mover_side * ptype
        self.pieces[mover_side].append((src_x, src_y, ptype))

        if captured != EMPTY:
            ctype = abs(captured)
            cside = RED if captured > 0 else BLACK
            self.board[dst_y][dst_x] = captured
            self.pieces[cside].append((dst_x, dst_y, ctype))

        if ptype == KING:
            self.king_pos[mover_side] = (src_x, src_y)

        self.hash_val = old_hash
        self.stm = mover_side

        return move

    # -----------------------------------------------------------------------
    # Move generation
    # -----------------------------------------------------------------------

    def generate_moves(self, side=None):
        if side is None:
            side = self.stm
        moves = []
        for x, y, ptype in self.pieces[side]:
            self._gen_piece_moves(x, y, ptype, side, moves)
        return moves

    def generate_captures(self, side=None):
        if side is None:
            side = self.stm
        moves = []
        for x, y, ptype in self.pieces[side]:
            self._gen_captures_for(x, y, ptype, side, moves)
        return moves

    def _gen_piece_moves(self, x, y, ptype, side, moves):
        if ptype == KING:
            self._gen_king_moves(x, y, side, moves)
        elif ptype == ADVISOR:
            self._gen_advisor_moves(x, y, side, moves)
        elif ptype == ELEPHANT:
            self._gen_elephant_moves(x, y, side, moves)
        elif ptype == HORSE:
            self._gen_horse_moves(x, y, side, moves)
        elif ptype == ROOK:
            self._gen_rook_moves(x, y, side, moves)
        elif ptype == CANNON:
            self._gen_cannon_moves(x, y, side, moves)
        elif ptype == PAWN:
            self._gen_pawn_moves(x, y, side, moves)

    def _gen_captures_for(self, x, y, ptype, side, moves):
        if ptype == KING:
            self._gen_king_captures(x, y, side, moves)
        elif ptype == ADVISOR:
            self._gen_advisor_captures(x, y, side, moves)
        elif ptype == ELEPHANT:
            self._gen_elephant_captures(x, y, side, moves)
        elif ptype == HORSE:
            self._gen_horse_captures(x, y, side, moves)
        elif ptype == ROOK:
            self._gen_rook_captures(x, y, side, moves)
        elif ptype == CANNON:
            self._gen_cannon_captures(x, y, side, moves)
        elif ptype == PAWN:
            self._gen_pawn_captures(x, y, side, moves)

    def _is_friendly(self, x, y, side):
        val = self.board[y][x]
        return val != EMPTY and (val > 0) == (side == RED)

    def _is_enemy(self, x, y, side):
        val = self.board[y][x]
        return val != EMPTY and (val > 0) != (side == RED)

    # ---- King ----
    def _gen_king_moves(self, x, y, side, moves):
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nx, ny = x + dx, y + dy
            if self.in_palace(nx, ny, side) and not self._is_friendly(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))
        opp_side = -side
        opp_kx, opp_ky = self.king_pos[opp_side]
        if opp_kx == x:
            blocked = False
            step = 1 if opp_ky > y else -1
            cy = y + step
            while cy != opp_ky:
                if self.board[cy][x] != EMPTY:
                    blocked = True
                    break
                cy += step
            if not blocked:
                moves.append(pack_move(x, y, opp_kx, opp_ky))

    def _gen_king_captures(self, x, y, side, moves):
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nx, ny = x + dx, y + dy
            if self.in_palace(nx, ny, side) and self._is_enemy(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))
        opp_side = -side
        opp_kx, opp_ky = self.king_pos[opp_side]
        if opp_kx == x:
            blocked = False
            step = 1 if opp_ky > y else -1
            cy = y + step
            while cy != opp_ky:
                if self.board[cy][x] != EMPTY:
                    blocked = True
                    break
                cy += step
            if not blocked:
                moves.append(pack_move(x, y, opp_kx, opp_ky))

    # ---- Advisor ----
    def _gen_advisor_moves(self, x, y, side, moves):
        for dx, dy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            nx, ny = x + dx, y + dy
            if self.in_palace(nx, ny, side) and not self._is_friendly(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))

    def _gen_advisor_captures(self, x, y, side, moves):
        for dx, dy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            nx, ny = x + dx, y + dy
            if self.in_palace(nx, ny, side) and self._is_enemy(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))

    # ---- Elephant ----
    def _gen_elephant_moves(self, x, y, side, moves):
        for dx, dy, ex, ey in [(-2, -2, -1, -1), (-2, 2, -1, 1), (2, -2, 1, -1), (2, 2, 1, 1)]:
            nx, ny = x + dx, y + dy
            bx, by = x + ex, y + ey
            if self.in_bounds(nx, ny) and self.on_own_side(ny, side):
                if self.board[by][bx] == EMPTY and not self._is_friendly(nx, ny, side):
                    moves.append(pack_move(x, y, nx, ny))

    def _gen_elephant_captures(self, x, y, side, moves):
        for dx, dy, ex, ey in [(-2, -2, -1, -1), (-2, 2, -1, 1), (2, -2, 1, -1), (2, 2, 1, 1)]:
            nx, ny = x + dx, y + dy
            bx, by = x + ex, y + ey
            if self.in_bounds(nx, ny) and self.on_own_side(ny, side):
                if self.board[by][bx] == EMPTY and self._is_enemy(nx, ny, side):
                    moves.append(pack_move(x, y, nx, ny))

    # ---- Horse ----
    def _gen_horse_moves(self, x, y, side, moves):
        jumps = [
            (-1, -2, 0, -1), (1, -2, 0, -1),
            (-2, -1, -1, 0), (2, -1, 1, 0),
            (-2, 1, -1, 0), (2, 1, 1, 0),
            (-1, 2, 0, 1), (1, 2, 0, 1),
        ]
        for dx, dy, lx, ly in jumps:
            nx, ny = x + dx, y + dy
            bx, by = x + lx, y + ly
            if self.in_bounds(nx, ny) and self.board[by][bx] == EMPTY and not self._is_friendly(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))

    def _gen_horse_captures(self, x, y, side, moves):
        jumps = [
            (-1, -2, 0, -1), (1, -2, 0, -1),
            (-2, -1, -1, 0), (2, -1, 1, 0),
            (-2, 1, -1, 0), (2, 1, 1, 0),
            (-1, 2, 0, 1), (1, 2, 0, 1),
        ]
        for dx, dy, lx, ly in jumps:
            nx, ny = x + dx, y + dy
            bx, by = x + lx, y + ly
            if self.in_bounds(nx, ny) and self.board[by][bx] == EMPTY and self._is_enemy(nx, ny, side):
                moves.append(pack_move(x, y, nx, ny))

    # ---- Rook ----
    def _gen_rook_moves(self, x, y, side, moves):
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = x + dx, y + dy
            while self.in_bounds(nx, ny):
                if self.board[ny][nx] == EMPTY:
                    moves.append(pack_move(x, y, nx, ny))
                else:
                    if self._is_enemy(nx, ny, side):
                        moves.append(pack_move(x, y, nx, ny))
                    break
                nx += dx
                ny += dy

    def _gen_rook_captures(self, x, y, side, moves):
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = x + dx, y + dy
            while self.in_bounds(nx, ny):
                if self.board[ny][nx] == EMPTY:
                    nx += dx
                    ny += dy
                else:
                    if self._is_enemy(nx, ny, side):
                        moves.append(pack_move(x, y, nx, ny))
                    break

    # ---- Cannon ----
    def _gen_cannon_moves(self, x, y, side, moves):
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = x + dx, y + dy
            while self.in_bounds(nx, ny) and self.board[ny][nx] == EMPTY:
                moves.append(pack_move(x, y, nx, ny))
                nx += dx
                ny += dy
            if self.in_bounds(nx, ny):
                nx += dx
                ny += dy
                while self.in_bounds(nx, ny):
                    if self.board[ny][nx] != EMPTY:
                        if self._is_enemy(nx, ny, side):
                            moves.append(pack_move(x, y, nx, ny))
                        break
                    nx += dx
                    ny += dy

    def _gen_cannon_captures(self, x, y, side, moves):
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = x + dx, y + dy
            while self.in_bounds(nx, ny) and self.board[ny][nx] == EMPTY:
                nx += dx
                ny += dy
            if self.in_bounds(nx, ny):
                nx += dx
                ny += dy
                while self.in_bounds(nx, ny):
                    if self.board[ny][nx] != EMPTY:
                        if self._is_enemy(nx, ny, side):
                            moves.append(pack_move(x, y, nx, ny))
                        break
                    nx += dx
                    ny += dy

    # ---- Pawn ----
    def _gen_pawn_moves(self, x, y, side, moves):
        if side == RED:
            forward = (0, 1)
            crossed = y >= 5
        else:
            forward = (0, -1)
            crossed = y <= 4
        nx, ny = x + forward[0], y + forward[1]
        if self.in_bounds(nx, ny) and not self._is_friendly(nx, ny, side):
            moves.append(pack_move(x, y, nx, ny))
        if crossed:
            for dx in [-1, 1]:
                nx, ny = x + dx, y
                if self.in_bounds(nx, ny) and not self._is_friendly(nx, ny, side):
                    moves.append(pack_move(x, y, nx, ny))

    def _gen_pawn_captures(self, x, y, side, moves):
        if side == RED:
            forward = (0, 1)
            crossed = y >= 5
        else:
            forward = (0, -1)
            crossed = y <= 4
        nx, ny = x + forward[0], y + forward[1]
        if self.in_bounds(nx, ny) and self._is_enemy(nx, ny, side):
            moves.append(pack_move(x, y, nx, ny))
        if crossed:
            for dx in [-1, 1]:
                nx, ny = x + dx, y
                if self.in_bounds(nx, ny) and self._is_enemy(nx, ny, side):
                    moves.append(pack_move(x, y, nx, ny))

    # -----------------------------------------------------------------------
    # Check detection
    # -----------------------------------------------------------------------

    def in_check(self, side=None):
        if side is None:
            side = self.stm
        return self._is_attacked(self.king_pos[side][0], self.king_pos[side][1], side)

    def _is_attacked(self, x, y, side):
        """Check if square (x,y) is attacked by opponent of `side`."""
        opp = -side

        # Flying general
        opp_kx, opp_ky = self.king_pos[opp]
        if opp_kx == x:
            blocked = False
            step = 1 if opp_ky > y else -1
            cy = y + step
            while cy != opp_ky:
                if self.board[cy][x] != EMPTY:
                    blocked = True
                    break
                cy += step
            if not blocked:
                return True

        for px, py, ptype in self.pieces[opp]:
            if ptype == KING:
                continue
            if self._piece_attacks(px, py, ptype, opp, x, y):
                return True
        return False

    def _piece_attacks(self, px, py, ptype, pside, tx, ty):
        if ptype == ADVISOR:
            if abs(px - tx) == 1 and abs(py - ty) == 1 and self.in_palace(tx, ty, pside):
                return True
        elif ptype == ELEPHANT:
            dx, dy = tx - px, ty - py
            if abs(dx) == 2 and abs(dy) == 2 and self.on_own_side(ty, pside):
                bx, by = px + dx // 2, py + dy // 2
                if self.board[by][bx] == EMPTY:
                    return True
        elif ptype == HORSE:
            dx, dy = tx - px, ty - py
            if abs(dx) == 1 and abs(dy) == 2:
                return self.board[py + (1 if dy > 0 else -1)][px] == EMPTY
            if abs(dx) == 2 and abs(dy) == 1:
                return self.board[py][px + (1 if dx > 0 else -1)] == EMPTY
        elif ptype == ROOK:
            if px == tx:
                step = 1 if ty > py else -1
                cy = py + step
                while cy != ty:
                    if self.board[cy][px] != EMPTY:
                        return False
                    cy += step
                return True
            if py == ty:
                step = 1 if tx > px else -1
                cx = px + step
                while cx != tx:
                    if self.board[py][cx] != EMPTY:
                        return False
                    cx += step
                return True
        elif ptype == CANNON:
            if px == tx:
                count = 0
                step = 1 if ty > py else -1
                cy = py + step
                while cy != ty:
                    if self.board[cy][px] != EMPTY:
                        count += 1
                    cy += step
                return count == 1
            if py == ty:
                count = 0
                step = 1 if tx > px else -1
                cx = px + step
                while cx != tx:
                    if self.board[py][cx] != EMPTY:
                        count += 1
                    cx += step
                return count == 1
        elif ptype == PAWN:
            if pside == RED:
                if ty == py + 1 and tx == px:
                    return True
                if py >= 5 and abs(tx - px) == 1 and ty == py:
                    return True
            else:
                if ty == py - 1 and tx == px:
                    return True
                if py <= 4 and abs(tx - px) == 1 and ty == py:
                    return True
        return False

    def is_legal_move(self, move):
        captured = self.make_move(move)
        in_chk = self.in_check(-self.stm)
        self.unmake_move()
        return not in_chk

    def legal_moves(self, side=None):
        if side is None:
            side = self.stm
        pseudo = self.generate_moves(side)
        legal = []
        for move in pseudo:
            captured = self.make_move(move)
            in_chk = self.in_check(self.stm)
            self.unmake_move()
            if not in_chk:
                legal.append(move)
        return legal

    # -----------------------------------------------------------------------
    # Evaluation
    # -----------------------------------------------------------------------

    def evaluate(self):
        """Evaluate from RED's perspective. Positive = good for Red."""
        score = 0

        for x, y, ptype in self.pieces[RED]:
            val = PIECE_VALUE[ptype]
            val += POS_TABLE[ptype][y][x]
            score += val

        for x, y, ptype in self.pieces[BLACK]:
            val = PIECE_VALUE[ptype]
            val += POS_TABLE[ptype][9 - y][x]
            score -= val

        # King safety
        rx, ry = self.king_pos[RED]
        for _, _, ptype in self.pieces[RED]:
            if ptype in (ADVISOR, ELEPHANT):
                if abs(rx - 4) <= 1 and ry <= 2:
                    score += 10
        bx, by = self.king_pos[BLACK]
        for _, _, ptype in self.pieces[BLACK]:
            if ptype in (ADVISOR, ELEPHANT):
                if abs(bx - 4) <= 1 and by >= 7:
                    score -= 10

        return score

    # -----------------------------------------------------------------------
    # Repetition detection
    # -----------------------------------------------------------------------

    def has_repeated(self, move, count=3):
        """Check if making this move would create a repeated position."""
        self.make_move(move)
        repeated = 0
        target_hash = self.hash_val
        for i in range(len(self.move_history) - 2, -1, -2):
            if self.move_history[i][2] == target_hash:
                repeated += 1
                if repeated >= count - 1:
                    self.unmake_move()
                    return True
        self.unmake_move()
        return False

    # -----------------------------------------------------------------------
    # Debug
    # -----------------------------------------------------------------------

    def display(self):
        symbols = {EMPTY: '.', 1: 'K', 2: 'A', 3: 'B', 4: 'N', 5: 'R', 6: 'C', 7: 'P'}
        for y in range(ROWS - 1, -1, -1):
            row = []
            for x in range(COLS):
                val = self.board[y][x]
                if val == EMPTY:
                    row.append(' .')
                elif val > 0:
                    row.append(' ' + symbols[val])
                else:
                    row.append(' ' + symbols[-val].lower())
            print(''.join(row))
        print()


# ---------------------------------------------------------------------------
# Opening Book
# ---------------------------------------------------------------------------

def load_opening_book():
    """Return dict: key -> (source, target) for our next move.

    Keys are tuples of (side, str(our_moves)) so Red and Black
    don't collide on empty key.
    """
    book = {}

    # Red openings
    # 当头炮 (Cannon to center)
    book[(RED, str([]))] = ("h2", "e2")
    # After 当头炮, if opponent does nothing special, advance left horse
    book[(RED, str([("h2", "e2")]))] = ("b0", "c2")
    # 飞相局 (Elephant)
    book[(RED, str([("g2", "e2")]))] = ("a0", "a1")

    # Black responses to 当头炮
    # Black: also center cannon
    book[(BLACK, str([]))] = ("h7", "e7")
    # Black: left horse guard
    book[(BLACK, str([("h7", "e7")]))] = ("b9", "c7")

    return book


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

class Search:
    def __init__(self, board):
        self.board = board
        self.tt = TranspositionTable()
        self.start_time = 0
        self.time_limit = 3.5
        self.hard_limit = 4.3
        self.nodes_searched = 0
        self.best_move = 0
        self.search_depth = 0
        self.terminated = False

    def check_time(self):
        if time.time() - self.start_time > self.time_limit:
            self.terminated = True

    def hard_timeout(self):
        return time.time() - self.start_time > self.hard_limit

    def order_moves(self, moves, best_move, depth, ply):
        scores = []
        for move in moves:
            score = 0
            if move == best_move:
                score += 1000000
            src_x, src_y, dst_x, dst_y = unpack_move(move)
            captured = self.board.board[dst_y][dst_x]
            if captured != EMPTY:
                attacker = self.board.get_type(src_x, src_y)
                victim = abs(captured)
                score += MVV_SCORE.get(victim, 0) * 10 - attacker
            if self.board.killer_moves.get(ply) == move:
                score += 50000
            key = (self.board.get_type(src_x, src_y), src_x, src_y, dst_x, dst_y)
            score += self.board.history_heuristic.get(key, 0)
            scores.append(score)
        paired = list(zip(moves, scores))
        paired.sort(key=lambda x: -x[1])
        return [p[0] for p in paired]

    def quiescence(self, alpha, beta, ply):
        if self.hard_timeout():
            return alpha

        self.nodes_searched += 1
        stand_pat = self.board.evaluate()
        if self.board.stm == BLACK:
            stand_pat = -stand_pat

        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        captures = self.board.generate_captures()
        cap_scores = []
        for move in captures:
            src_x, src_y, dst_x, dst_y = unpack_move(move)
            captured = self.board.board[dst_y][dst_x]
            if captured != EMPTY:
                attacker = self.board.get_type(src_x, src_y)
                victim = abs(captured)
                cap_scores.append(MVV_SCORE.get(victim, 0) * 10 - attacker)
            else:
                cap_scores.append(0)
        paired = list(zip(captures, cap_scores))
        paired.sort(key=lambda x: -x[1])

        for move in [p[0] for p in paired]:
            src_x, src_y, dst_x, dst_y = unpack_move(move)
            if self.board.board[dst_y][dst_x] == EMPTY:
                continue

            captured = self.board.make_move(move)
            if self.board.in_check(-self.board.stm):
                self.board.unmake_move()
                continue

            score = -self.quiescence(-beta, -alpha, ply + 1)
            self.board.unmake_move()

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def pvs(self, alpha, beta, depth, ply):
        """PVS/NegaScout search."""
        if self.terminated or self.hard_timeout():
            return alpha

        self.nodes_searched += 1
        if self.nodes_searched & 4095 == 0:
            self.check_time()

        # Repetition detection
        target_hash = self.board.hash_val
        rep_count = 0
        # Scan every other move (same side's positions)
        start = len(self.board.move_history) - 1
        if start >= 0:
            for i in range(start, -1, -2):
                if self.board.move_history[i][2] == target_hash:
                    rep_count += 1
                    if rep_count >= 2:
                        return 0

        # Mate distance pruning
        if alpha < -10000 + ply:
            alpha = -10000 + ply
            if alpha >= beta:
                return alpha
        if beta > 10000 - ply:
            beta = 10000 - ply
            if alpha >= beta:
                return alpha

        # TT probe
        tt_score, tt_move = self.tt.probe(self.board.hash_val, depth, alpha, beta)
        if tt_score is not None:
            return tt_score

        in_check = self.board.in_check()

        # Quiescence at leaf
        if depth <= 0 and not in_check:
            return self.quiescence(alpha, beta, ply)

        # Null move pruning
        if depth >= 3 and not in_check:
            major = len([p for p in self.board.pieces[self.board.stm] if p[2] in (ROOK, CANNON, HORSE)])
            if major > 0:
                self.board.hash_val ^= ZOBRIST_SIDE
                self.board.stm = -self.board.stm
                null_reduction = 2 + depth // 4
                score = -self.pvs(-beta, -beta + 1, depth - null_reduction - 1, ply + 1)
                self.board.stm = -self.board.stm
                self.board.hash_val ^= ZOBRIST_SIDE
                if score >= beta:
                    return beta

        # Generate moves
        moves = self.board.generate_moves()
        if not moves:
            if in_check:
                return -10000 + ply
            return 0

        moves = self.order_moves(moves, tt_move, depth, ply)

        search_depth = depth - 1
        if in_check and depth <= 0:
            search_depth = 0  # check extension
        elif in_check:
            search_depth = depth  # no reduction when in check

        best_move = 0
        moves_searched = 0
        original_alpha = alpha

        for move in moves:
            # Skip repetitions
            if self.board.has_repeated(move, 3):
                continue

            captured = self.board.make_move(move)
            if self.board.in_check(-self.board.stm):
                self.board.unmake_move()
                continue

            if moves_searched == 0:
                score = -self.pvs(-beta, -alpha, search_depth, ply + 1)
            else:
                score = -self.pvs(-alpha - 1, -alpha, search_depth, ply + 1)
                if score > alpha and score < beta:
                    score = -self.pvs(-beta, -alpha, search_depth, ply + 1)

            self.board.unmake_move()

            if self.terminated:
                return alpha

            moves_searched += 1

            if score > alpha:
                alpha = score
                best_move = move

            if alpha >= beta:
                self.board.killer_moves[ply] = move
                src_x, src_y, dst_x, dst_y = unpack_move(move)
                key = (self.board.get_type(src_x, src_y), src_x, src_y, dst_x, dst_y)
                self.board.history_heuristic[key] = self.board.history_heuristic.get(key, 0) + depth * depth
                break

        if not self.terminated:
            if alpha <= original_alpha:
                tt_flag = TT_ALPHA
            elif alpha >= beta:
                tt_flag = TT_BETA
            else:
                tt_flag = TT_EXACT
            self.tt.store(self.board.hash_val, depth, tt_flag, alpha, best_move)

        return alpha

    def find_best_move(self):
        """Iterative deepening search."""
        self.start_time = time.time()
        self.nodes_searched = 0
        self.terminated = False
        self.best_move = 0
        self.search_depth = 0
        self.board.reset_search_state()

        legal = self.board.legal_moves()
        if not legal:
            return 0
        if len(legal) == 1:
            return legal[0]

        # Immediate checkmate check
        for move in legal:
            self.board.make_move(move)
            opp_legal = self.board.legal_moves()
            self.board.unmake_move()
            if not opp_legal:
                return move

        self.tt.new_search()

        for depth in range(1, 64):
            self.search_depth = depth
            self.terminated = False

            score = self.pvs(-20000, 20000, depth, 0)

            if self.terminated:
                break

            _, best = self.tt.probe(self.board.hash_val, 0, -20000, 20000)
            if best:
                self.best_move = best
                # Verify the TT best move is legal
                if self.best_move not in legal:
                    self.best_move = legal[0]

            # Mate found
            if score > 9000 or score < -9000:
                break

            elapsed = time.time() - self.start_time
            if elapsed > self.time_limit * 0.8:
                break

        # Fallback
        if self.best_move == 0:
            self.best_move = legal[0]
        elif self.best_move not in legal:
            self.best_move = legal[0]

        return self.best_move


# ---------------------------------------------------------------------------
# Botzone I/O
# ---------------------------------------------------------------------------

def coord_to_str(x, y):
    return chr(ord('a') + x) + str(y)


def str_to_coord(s):
    return ord(s[0]) - ord('a'), int(s[1])


def apply_move(board, src, dst):
    src_x, src_y = str_to_coord(src)
    dst_x, dst_y = str_to_coord(dst)
    move = pack_move(src_x, src_y, dst_x, dst_y)
    board.make_move(move)


def parse_and_recover(data):
    """Parse Botzone input, recover board state, and return (board, our_side).

    Botzone protocol (recovery algorithm):
      turn_id = len(responses)
      for i in range(turn_id):
          apply requests[i] (skip if source == "-1")
          apply responses[i]
      apply requests[turn_id] (skip if source == "-1")

    Side detection: requests[0].source == "-1" means WE are Red.
    """
    requests = data["requests"]
    responses = data["responses"]

    if requests[0]["source"] == "-1":
        our_side = RED
    else:
        our_side = BLACK

    board = Board()
    board.setup_initial()

    turn_id = len(responses)
    for i in range(turn_id):
        req = requests[i]
        if req["source"] != "-1":
            apply_move(board, req["source"], req["target"])
        resp = responses[i]
        apply_move(board, resp["source"], resp["target"])

    if turn_id < len(requests):
        req = requests[turn_id]
        if req["source"] != "-1":
            apply_move(board, req["source"], req["target"])

    return board, our_side


def main():
    try:
        line = sys.stdin.readline()
        if not line:
            result = {"response": {"source": "-1", "target": "-1"}}
            print(json.dumps(result, ensure_ascii=False))
            return

        data = json.loads(line)
        requests = data["requests"]
        responses = data["responses"]

        board, our_side = parse_and_recover(data)

        # Opening book
        opening_book = load_opening_book()
        our_moves = [(resp["source"], resp["target"]) for resp in responses]
        book_key = (our_side, str(our_moves))
        if book_key in opening_book:
            src, dst = opening_book[book_key]
            src_x, src_y = str_to_coord(src)
            dst_x, dst_y = str_to_coord(dst)
            move = pack_move(src_x, src_y, dst_x, dst_y)
            if board.is_legal_move(move):
                result = {"response": {"source": src, "target": dst}}
                print(json.dumps(result, ensure_ascii=False))
                return

        # Search
        searcher = Search(board)
        best = searcher.find_best_move()

        if best == 0:
            result = {"response": {"source": "-1", "target": "-1"}}
        else:
            src_x, src_y, dst_x, dst_y = unpack_move(best)
            src_str = coord_to_str(src_x, src_y)
            dst_str = coord_to_str(dst_x, dst_y)
            result = {"response": {"source": src_str, "target": dst_str}}

        out = json.dumps(result, ensure_ascii=False)
        sys.stdout.write(out)
        sys.stdout.flush()

    except Exception:
        error_result = {"response": {"source": "-1", "target": "-1"}}
        try:
            sys.stdout.write(json.dumps(error_result, ensure_ascii=False))
            sys.stdout.flush()
        except Exception:
            pass


if __name__ == "__main__":
    main()
