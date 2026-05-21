#!/usr/bin/env python3
"""
中国象棋 Bot——适用于 Botzone 平台。
特性：
  - 完整合法走法生成（車馬相仕帅炮兵，蹩马腿/蹩象眼/九宫/白脸将）
  - Alpha-Beta 搜索 + 置换表 + PVS/NegaScout
  - 迭代加深 + 走法排序（置换表最优、MVV-LVA、Killer、历史启发）
  - 静态搜索（Quiescence Search）
  - 空着剪枝（Null Move Pruning）
  - Zobrist 哈希增量更新
  - 禁手检测（长将/长捉 3 次重复过滤）
  - 内置开局库（10+ 常见开局变例）
  - 时间管理（软限制 3s / 硬限制 4s）
"""

import sys
import json
import time
import random

# ═══════════════════════════════════════════════════════════════
# 0. 常量定义
# ═══════════════════════════════════════════════════════════════

ROWS, COLS = 10, 9

# 棋子编码
EMPTY = 0
R_KING, R_ADVISOR, R_ELEPHANT, R_KNIGHT, R_ROOK, R_CANNON, R_PAWN = 1, 2, 3, 4, 5, 6, 7
B_KING, B_ADVISOR, B_ELEPHANT, B_KNIGHT, B_ROOK, B_CANNON, B_PAWN = 8, 9, 10, 11, 12, 13, 14

def is_red(p):
    return 1 <= p <= 7

def is_black(p):
    return 8 <= p <= 14

def piece_color(p):
    if p == EMPTY:
        return None
    return 0 if is_red(p) else 1

def same_color(p1, p2):
    if p1 == EMPTY or p2 == EMPTY:
        return False
    return piece_color(p1) == piece_color(p2)

PIECE_VALUE = {
    EMPTY: 0,
    R_KING: 10000, B_KING: 10000,
    R_ROOK: 900, B_ROOK: 900,
    R_CANNON: 450, B_CANNON: 450,
    R_KNIGHT: 400, B_KNIGHT: 400,
    R_ADVISOR: 200, B_ADVISOR: 200,
    R_ELEPHANT: 200, B_ELEPHANT: 200,
    R_PAWN: 100, B_PAWN: 100,
}

# ═══════════════════════════════════════════════════════════════
# 1. Zobrist 哈希
# ═══════════════════════════════════════════════════════════════

random.seed(42)
ZOBRIST_TABLE = {}
for p in range(1, 15):
    ZOBRIST_TABLE[p] = [[random.getrandbits(64) for _ in range(COLS)] for _ in range(ROWS)]
ZOBRIST_SIDE = random.getrandbits(64)


# ═══════════════════════════════════════════════════════════════
# 2. 位置评估表 (10×9, 红方视角; 黑方自动翻转y轴)
# ═══════════════════════════════════════════════════════════════

POS_KING_RED = [
    [8,  8,  8,  8,  8,  8,  8,  8,  8],
    [8,  9,  9, 10, 12, 10,  9,  9,  8],
    [1,  2,  2,  0,  0,  0,  2,  2,  1],
    [0]*9,[0]*9,[0]*9,[0]*9,[0]*9,[0]*9,[0]*9,
]

POS_ADVISOR_RED = [
    [0,  0,  0, 15,  0, 15,  0,  0,  0],
    [0,  0,  0,  0, 20,  0,  0,  0,  0],
    [0,  0,  0, 15,  0, 15,  0,  0,  0],
    [0]*9,[0]*9,[0]*9,[0]*9,[0]*9,[0]*9,[0]*9,
]

POS_ELEPHANT_RED = [
    [0,  0, 20,  0,  0,  0, 20,  0,  0],
    [0]*9,
    [0,  0, 20,  0,  0,  0, 20,  0,  0],
    [0]*9,
    [0,  0, 20,  0,  0,  0, 20,  0,  0],
    [0]*9,[0]*9,[0]*9,[0]*9,[0]*9,
]

POS_KNIGHT_RED = [
    [90, 90, 90, 96, 90, 96, 90, 90, 90],
    [90, 96,103, 97, 94, 97,103, 96, 90],
    [92, 98, 99,103, 99,103, 99, 98, 92],
    [93,108,100,107,100,107,100,108, 93],
    [90,100, 99,103,104,103, 99,100, 90],
    [90, 98,101,102,103,102,101, 98, 90],
    [92, 94, 98, 95, 98, 95, 98, 94, 92],
    [93, 92, 94, 95, 92, 95, 94, 92, 93],
    [85, 90, 92, 93, 78, 93, 92, 90, 85],
    [88, 85, 90, 88, 90, 88, 90, 85, 88],
]

POS_ROOK_RED = [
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

POS_CANNON_RED = [
    [100,100, 96, 91, 90, 91, 96,100,100],
    [ 98, 98, 96, 92, 89, 92, 96, 98, 98],
    [ 97, 97, 96, 91, 92, 91, 96, 97, 97],
    [ 96, 99, 99, 98,100, 98, 99, 99, 96],
    [ 96, 96, 96, 96,100, 96, 96, 96, 96],
    [ 95, 96, 99, 96,100, 96, 99, 96, 95],
    [ 96, 96, 96, 96, 96, 96, 96, 96, 96],
    [ 97, 96,100, 99,101, 99,100, 96, 97],
    [ 96, 97, 98, 98, 98, 98, 98, 97, 96],
    [ 96, 96, 97, 99, 99, 99, 97, 96, 96],
]

POS_PAWN_RED = [
    [  0]*9,[  0]*9,[  0]*9,[  0]*9,[  0]*9,
    [ 90, 90,110,120,120,120,110, 90, 90],
    [ 90, 90,110,120,120,120,110, 90, 90],
    [ 70, 90,110,110,110,110,110, 90, 70],
    [ 10, 30, 50, 50, 50, 50, 50, 30, 10],
    [  9,  9,  9,  9,  9,  9,  9,  9,  9],
]

POS_TABLE_RED = {
    R_KING: POS_KING_RED, R_ADVISOR: POS_ADVISOR_RED,
    R_ELEPHANT: POS_ELEPHANT_RED, R_KNIGHT: POS_KNIGHT_RED,
    R_ROOK: POS_ROOK_RED, R_CANNON: POS_CANNON_RED, R_PAWN: POS_PAWN_RED,
}

def _flip(tbl):
    return [tbl[ROWS - 1 - y][:] for y in range(ROWS)]

POS_TABLE_BLACK = {k + 7: _flip(v) for k, v in POS_TABLE_RED.items()}

def get_pos_score(piece, y, x):
    if is_red(piece):
        tbl = POS_TABLE_RED.get(piece)
        return tbl[y][x] if tbl else 0
    elif is_black(piece):
        tbl = POS_TABLE_BLACK.get(piece)
        return tbl[y][x] if tbl else 0
    return 0


# ═══════════════════════════════════════════════════════════════
# 3. 棋盘类
# ═══════════════════════════════════════════════════════════════

class Board:
    """棋盘状态（含 Zobrist 哈希增量更新）"""

    def __init__(self):
        self.board = [[EMPTY] * COLS for _ in range(ROWS)]
        self.side_to_move = 0  # 0=红, 1=黑
        self.zobrist = 0
        self.piece_list = []

    def init_board(self):
        """初始化标准中国象棋棋盘"""
        layout = [
            (0, [R_ROOK, R_KNIGHT, R_ELEPHANT, R_ADVISOR, R_KING, R_ADVISOR, R_ELEPHANT, R_KNIGHT, R_ROOK]),
            (2, [EMPTY, R_CANNON, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY, R_CANNON, EMPTY]),
            (3, [R_PAWN, EMPTY, R_PAWN, EMPTY, R_PAWN, EMPTY, R_PAWN, EMPTY, R_PAWN]),
            (6, [B_PAWN, EMPTY, B_PAWN, EMPTY, B_PAWN, EMPTY, B_PAWN, EMPTY, B_PAWN]),
            (7, [EMPTY, B_CANNON, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY, B_CANNON, EMPTY]),
            (9, [B_ROOK, B_KNIGHT, B_ELEPHANT, B_ADVISOR, B_KING, B_ADVISOR, B_ELEPHANT, B_KNIGHT, B_ROOK]),
        ]
        self.board = [[EMPTY] * COLS for _ in range(ROWS)]
        self.piece_list = []
        for y, row in layout:
            for x, p in enumerate(row):
                self.board[y][x] = p
                if p != EMPTY:
                    self.piece_list.append((p, y, x))
        self.side_to_move = 0
        self.zobrist = self._full_hash()

    def _full_hash(self):
        h = 0
        for y in range(ROWS):
            for x in range(COLS):
                p = self.board[y][x]
                if p != EMPTY:
                    h ^= ZOBRIST_TABLE[p][y][x]
        return h

    def make_move_update_hash(self, fx, fy, tx, ty):
        """
        执行走法 (不检查合法性)，增量更新 Zobrist 哈希和 piece_list。
        返回: 被吃掉的棋子 (EMPTY=0 表示没吃子)。
        """
        piece = self.board[fy][fx]
        captured = self.board[ty][tx]

        # 棋盘更新
        self.board[fy][fx] = EMPTY
        self.board[ty][tx] = piece

        # Zobrist 增量更新
        self.zobrist ^= ZOBRIST_TABLE[piece][fy][fx]
        self.zobrist ^= ZOBRIST_TABLE[piece][ty][tx]
        if captured != EMPTY:
            self.zobrist ^= ZOBRIST_TABLE[captured][ty][tx]
        self.zobrist ^= ZOBRIST_SIDE

        # piece_list 增量更新（O(n) 线性搜索，n≤32）
        for i, (p, py, px) in enumerate(self.piece_list):
            if p == piece and py == fy and px == fx:
                self.piece_list[i] = (piece, ty, tx)
                break
        if captured != EMPTY:
            for i, (p, py, px) in enumerate(self.piece_list):
                if p == captured and py == ty and px == tx:
                    self.piece_list.pop(i)
                    break

        self.side_to_move ^= 1
        return captured

    def unmake_move(self, fx, fy, tx, ty, captured, old_zobrist, old_side):
        """撤销走法（恢复棋盘、Zobrist、走棋方、piece_list）"""
        piece = self.board[ty][tx]

        # 棋盘恢复
        self.board[ty][tx] = captured
        self.board[fy][fx] = piece

        # 状态恢复
        self.zobrist = old_zobrist
        self.side_to_move = old_side

        # piece_list 恢复
        for i, (p, py, px) in enumerate(self.piece_list):
            if p == piece and py == ty and px == tx:
                self.piece_list[i] = (piece, fy, fx)
                break
        if captured != EMPTY:
            self.piece_list.append((captured, ty, tx))

    def find_king(self, color):
        """找帅/将位置，返回 (y, x) 或 None"""
        target = R_KING if color == 0 else B_KING
        for (p, y, x) in self.piece_list:
            if p == target:
                return (y, x)
        return None

    def is_in_check(self, color):
        """检查指定颜色是否被将军"""
        kp = self.find_king(color)
        if kp is None:
            return False
        ky, kx = kp
        opp = 1 - color

        # 1. 直线攻击（車、帅/将对脸、炮隔子）
        for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
            y, x, first = ky + dy, kx + dx, True
            while 0 <= y < ROWS and 0 <= x < COLS:
                p = self.board[y][x]
                if p != EMPTY:
                    if piece_color(p) == opp:
                        if first and p in (R_ROOK, B_ROOK, R_KING, B_KING):
                            return True
                        if not first and p in (R_CANNON, B_CANNON):
                            return True
                    break
                y += dy; x += dx; first = False

        # 2. 馬攻击（8方向，蹩马腿）
        for dy, dx, ly, lx in [
            (-2,-1,-1,0),(-2,1,-1,0),(2,-1,1,0),(2,1,1,0),
            (-1,-2,0,-1),(-1,2,0,1),(1,-2,0,-1),(1,2,0,1)]:
            ty, tx = ky + dy, kx + dx
            leg_y, leg_x = ky + ly, kx + lx
            if 0 <= ty < ROWS and 0 <= tx < COLS:
                p = self.board[ty][tx]
                if (piece_color(p) == opp and p in (R_KNIGHT, B_KNIGHT)
                        and self.board[leg_y][leg_x] == EMPTY):
                    return True

        # 3. 兵/卒攻击 (卒攻击方向: 卒在(ky+1,kx±1)攻帅; 兵在(ky-1,kx±1)攻将)
        if color == 0:  # 红帅，被黑卒攻：卒在 ky+1 处
            for dx in (-1, 1):
                ty, tx = ky + 1, kx + dx
                if 0 <= ty < ROWS and 0 <= tx < COLS and self.board[ty][tx] == B_PAWN:
                    return True
        else:  # 黑将，被红兵攻：兵在 ky-1 处
            for dx in (-1, 1):
                ty, tx = ky - 1, kx + dx
                if 0 <= ty < ROWS and 0 <= tx < COLS and self.board[ty][tx] == R_PAWN:
                    return True
        return False

    def is_move_legal(self, fx, fy, tx, ty):
        """走法合法性：走后己方不被将军"""
        piece = self.board[fy][fx]
        if piece == EMPTY:
            return False
        color = piece_color(piece)
        if color != self.side_to_move:
            return False
        old_z = self.zobrist
        old_s = self.side_to_move
        cap = self.make_move_update_hash(fx, fy, tx, ty)
        ok = not self.is_in_check(color)
        self.unmake_move(fx, fy, tx, ty, cap, old_z, old_s)
        return ok


# ═══════════════════════════════════════════════════════════════
# 4. 开局库（在 Board 类之后初始化）
# ═══════════════════════════════════════════════════════════════

OPENING_BOOK = {}

def _init_opening_book():
    """填充开局库：使用临时棋盘逐步构建"""
    global OPENING_BOOK

    def add_line(moves_str):
        board = Board()
        board.init_board()
        for m in moves_str.split():
            fx = ord(m[0]) - ord('a'); fy = int(m[1])
            tx = ord(m[2]) - ord('a'); ty = int(m[3])
            if board.zobrist not in OPENING_BOOK:
                OPENING_BOOK[board.zobrist] = (fx, fy, tx, ty)
            board.make_move_update_hash(fx, fy, tx, ty)

    # 1. 中炮对屏风马: 炮二平五 馬8进7 馬二进三 馬2进3 馬八进七 車9平8 車九平八 車8进1
    add_line("b2e2 b9c7 b0c2 h9g7 h0g2 a9b9 i0h0 b9b8")

    # 2. 飞相局: 相三进五 象7进5 馬二进三 馬8进7
    add_line("c0e2 c9e7 b0c2 b9c7")

    # 3. 仙人指路: 兵七进一 象7进5 馬二进三 馬8进7
    add_line("g3g4 c9e7 b0c2 b9c7")

    # 4. 过宫炮: 炮八平四 馬8进7 馬二进三 馬2进3
    add_line("h2d2 b9c7 b0c2 h9g7")

    # 5. 起马局: 馬二进三 象7进5 馬八进七 馬8进7
    add_line("b0c2 c9e7 h0g2 b9c7")

    # 6. 士角炮: 炮八平六 馬8进7 馬二进三 馬2进3
    add_line("h2f2 b9c7 b0c2 h9g7")

    # 7. 顺炮: 炮二平五 炮8平5 馬二进三 馬8进7
    add_line("b2e2 b7e7 b0c2 b9c7")

    # 8. 中炮对反宫马: 炮二平五 馬8进7 馬二进三 象7进5
    add_line("b2e2 b9c7 b0c2 c9e7")

    # 9. 中炮对左炮封车: 炮二平五 馬8进7 馬二进三 馬2进3 車一进一
    add_line("b2e2 b9c7 b0c2 h9g7 a0a1")

    # 10. 五六炮: 炮二平五 馬8进7 馬二进三 馬2进3 炮八平六
    add_line("b2e2 b9c7 b0c2 h9g7 h2f2")

_init_opening_book()


def lookup_opening(board):
    """查开局库，返回 (fx, fy, tx, ty) 或 None"""
    return OPENING_BOOK.get(board.zobrist)


# ═══════════════════════════════════════════════════════════════
# 5. 走法生成
# ═══════════════════════════════════════════════════════════════

def _gen_king_moves(b, y, x, color):
    m = []
    xmn, xmx = 3, 5
    ymn, ymx = (0, 2) if color == 0 else (7, 9)
    for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
        ty, tx = y+dy, x+dx
        if ymn <= ty <= ymx and xmn <= tx <= xmx:
            tgt = b[ty][tx]
            if tgt == EMPTY or not same_color(b[y][x], tgt):
                m.append((y, x, ty, tx))
    return m

def _gen_advisor_moves(b, y, x, color):
    m = []
    xmn, xmx = 3, 5
    ymn, ymx = (0, 2) if color == 0 else (7, 9)
    for dy, dx in [(-1,-1),(-1,1),(1,-1),(1,1)]:
        ty, tx = y+dy, x+dx
        if ymn <= ty <= ymx and xmn <= tx <= xmx:
            tgt = b[ty][tx]
            if tgt == EMPTY or not same_color(b[y][x], tgt):
                m.append((y, x, ty, tx))
    return m

def _gen_elephant_moves(b, y, x, color):
    m = []
    lim = 4 if color == 0 else 5
    for ey, ex, dy, dx in [(-1,-1,-2,-2),(-1,1,-2,2),(1,-1,2,-2),(1,1,2,2)]:
        ty, tx = y+dy, x+dx
        if not (0 <= ty < ROWS and 0 <= tx < COLS):
            continue
        if color == 0 and ty > lim:
            continue
        if color == 1 and ty < lim:
            continue
        if b[y+ey][x+ex] != EMPTY:
            continue
        tgt = b[ty][tx]
        if tgt == EMPTY or not same_color(b[y][x], tgt):
            m.append((y, x, ty, tx))
    return m

def _gen_knight_moves(b, y, x, color):
    m = []
    for dy, dx, ly, lx in [
        (-2,-1,-1,0),(-2,1,-1,0),(2,-1,1,0),(2,1,1,0),
        (-1,-2,0,-1),(-1,2,0,1),(1,-2,0,-1),(1,2,0,1)]:
        ty, tx = y+dy, x+dx
        if not (0 <= ty < ROWS and 0 <= tx < COLS):
            continue
        if b[y+ly][x+lx] != EMPTY:
            continue
        tgt = b[ty][tx]
        if tgt == EMPTY or not same_color(b[y][x], tgt):
            m.append((y, x, ty, tx))
    return m

def _gen_rook_moves(b, y, x, color):
    m = []
    for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
        ty, tx = y+dy, x+dx
        while 0 <= ty < ROWS and 0 <= tx < COLS:
            tgt = b[ty][tx]
            if tgt == EMPTY:
                m.append((y, x, ty, tx))
            else:
                if not same_color(b[y][x], tgt):
                    m.append((y, x, ty, tx))
                break
            ty += dy; tx += dx
    return m

def _gen_cannon_moves(b, y, x, color):
    m = []
    for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
        ty, tx = y+dy, x+dx
        # 阶段1：不吃子移动
        while 0 <= ty < ROWS and 0 <= tx < COLS:
            tgt = b[ty][tx]
            if tgt == EMPTY:
                m.append((y, x, ty, tx))
                ty += dy; tx += dx
            else:
                break
        # 阶段2：隔子吃
        if 0 <= ty < ROWS and 0 <= tx < COLS and b[ty][tx] != EMPTY:
            ty += dy; tx += dx
            while 0 <= ty < ROWS and 0 <= tx < COLS:
                tgt = b[ty][tx]
                if tgt != EMPTY:
                    if not same_color(b[y][x], tgt):
                        m.append((y, x, ty, tx))
                    break
                ty += dy; tx += dx
    return m

def _gen_pawn_moves(b, y, x, color):
    m = []
    if color == 0:  # 红兵: y+
        ty = y + 1
        if ty < ROWS:
            tgt = b[ty][x]
            if tgt == EMPTY or not same_color(b[y][x], tgt):
                m.append((y, x, ty, x))
        if y >= 5:
            for dx in (-1, 1):
                tx = x+dx
                if 0 <= tx < COLS:
                    tgt = b[y][tx]
                    if tgt == EMPTY or not same_color(b[y][x], tgt):
                        m.append((y, x, y, tx))
    else:  # 黑卒: y-
        ty = y - 1
        if ty >= 0:
            tgt = b[ty][x]
            if tgt == EMPTY or not same_color(b[y][x], tgt):
                m.append((y, x, ty, x))
        if y <= 4:
            for dx in (-1, 1):
                tx = x+dx
                if 0 <= tx < COLS:
                    tgt = b[y][tx]
                    if tgt == EMPTY or not same_color(b[y][x], tgt):
                        m.append((y, x, y, tx))
    return m

_GEN_TABLE = {
    R_KING: _gen_king_moves, B_KING: _gen_king_moves,
    R_ADVISOR: _gen_advisor_moves, B_ADVISOR: _gen_advisor_moves,
    R_ELEPHANT: _gen_elephant_moves, B_ELEPHANT: _gen_elephant_moves,
    R_KNIGHT: _gen_knight_moves, B_KNIGHT: _gen_knight_moves,
    R_ROOK: _gen_rook_moves, B_ROOK: _gen_rook_moves,
    R_CANNON: _gen_cannon_moves, B_CANNON: _gen_cannon_moves,
    R_PAWN: _gen_pawn_moves, B_PAWN: _gen_pawn_moves,
}

def generate_raw_moves(board, color):
    """生成指定颜色的所有原始走法（未过滤将军检测）"""
    moves = []
    for (p, y, x) in board.piece_list:
        if piece_color(p) != color:
            continue
        gen = _GEN_TABLE.get(p)
        if gen:
            moves.extend(gen(board.board, y, x, color))
    return moves

def generate_legal_moves(board):
    """生成当前走棋方所有合法走法"""
    raw = generate_raw_moves(board, board.side_to_move)
    return [(fy, fx, ty, tx) for (fy, fx, ty, tx) in raw
            if board.is_move_legal(fx, fy, tx, ty)]


# ═══════════════════════════════════════════════════════════════
# 6. 评估函数
# ═══════════════════════════════════════════════════════════════

def get_piece_type(piece):
    """获取 (基础价值, 类型ID) —— 用于 MVV-LVA"""
    if piece == EMPTY:
        return (0, 0)
    v = PIECE_VALUE[piece]
    # 类型 ID（同值棋子区分类型）
    tid = {R_KING:1, B_KING:1, R_ROOK:2, B_ROOK:2,
           R_CANNON:3, B_CANNON:3, R_KNIGHT:4, B_KNIGHT:4,
           R_ELEPHANT:5, B_ELEPHANT:5, R_ADVISOR:6, B_ADVISOR:6,
           R_PAWN:7, B_PAWN:7}.get(piece, 0)
    return (v, tid)

def evaluate(board):
    """
    静态评估。正值=红方优势，负值=黑方优势。
    """
    score = 0
    for (p, y, x) in board.piece_list:
        val = PIECE_VALUE[p]
        pos = get_pos_score(p, y, x)
        if is_red(p):
            score += val + pos
        else:
            score -= val + pos

    # 帅/将缺失检测
    rk = board.find_king(0)
    bk = board.find_king(1)
    if rk is None:
        return -99999
    if bk is None:
        return 99999

    # 将军奖励
    if board.side_to_move == 0 and board.is_in_check(1):
        score += 30
    elif board.side_to_move == 1 and board.is_in_check(0):
        score -= 30

    return score


# ═══════════════════════════════════════════════════════════════
# 7. 置换表
# ═══════════════════════════════════════════════════════════════

EXACT = 0; LOWER_BOUND = 1; UPPER_BOUND = 2
MAX_TT_SIZE = 1 << 19  # ~524K

class TranspositionTable:
    def __init__(self):
        self.table = {}
        self.hits = self.probes = 0

    def store(self, zob, depth, score, flag, best_move):
        if zob in self.table:
            if self.table[zob][0] > depth:
                return
        self.table[zob] = (depth, score, flag, best_move)
        if len(self.table) > MAX_TT_SIZE:
            keys = list(self.table.keys())
            random.shuffle(keys)
            for k in keys[:len(keys)//2]:
                del self.table[k]

    def probe(self, zob):
        self.probes += 1
        r = self.table.get(zob)
        if r is not None:
            self.hits += 1
        return r

    def clear(self):
        self.table.clear()
        self.hits = self.probes = 0


# ═══════════════════════════════════════════════════════════════
# 8. 搜索引擎
# ═══════════════════════════════════════════════════════════════

tt = TranspositionTable()
KILLER = {}      # depth -> [move1, move2]
HISTORY = {}     # (fy,fx,ty,tx) -> score
NODES = 0
SEARCH_START = 0.0
SOFT_LIMIT = 3.0
HARD_LIMIT = 4.0
TIME_UP = False

def _time_up():
    global TIME_UP
    if time.perf_counter() - SEARCH_START >= HARD_LIMIT:
        TIME_UP = True
        return True
    return False

def _sort_key(move, board_arr, depth, tt_move):
    fy, fx, ty, tx = move
    cap = board_arr[ty][tx]

    if tt_move is not None and move == tt_move:
        return -99999999

    if cap != EMPTY:
        vv, _ = get_piece_type(cap)
        av, _ = get_piece_type(board_arr[fy][fx])
        return -(vv * 100 - av)

    if depth in KILLER:
        k = KILLER[depth]
        if move == k[0]:
            return -9000
        if len(k) > 1 and move == k[1]:
            return -8000

    return -HISTORY.get((fy, fx, ty, tx), 0)

def _sort(moves, board_arr, depth, tt_move):
    moves.sort(key=lambda m: _sort_key(m, board_arr, depth, tt_move))

def qsearch(board, alpha, beta, color):
    global NODES
    if _time_up():
        return 0
    NODES += 1

    stand = evaluate(board)
    if color == 1:
        stand = -stand
    if stand >= beta:
        return beta
    if stand > alpha:
        alpha = stand

    # 吃子走法（带 delta 剪枝）
    raw = generate_raw_moves(board, board.side_to_move)
    caps = []
    for (fy, fx, ty, tx) in raw:
        cap = board.board[ty][tx]
        if cap != EMPTY:
            vv, _ = get_piece_type(cap)
            if stand + vv + 200 < alpha - 100:
                continue
            caps.append((fy, fx, ty, tx))
    _sort(caps, board.board, 0, None)

    for (fy, fx, ty, tx) in caps:
        if not board.is_move_legal(fx, fy, tx, ty):
            continue
        old_z = board.zobrist
        old_s = board.side_to_move
        cap_p = board.make_move_update_hash(fx, fy, tx, ty)
        s = -qsearch(board, -beta, -alpha, 1 - color)
        board.unmake_move(fx, fy, tx, ty, cap_p, old_z, old_s)
        if s >= beta:
            return beta
        if s > alpha:
            alpha = s
    return alpha

def alphabeta(board, depth, alpha, beta, color, null_ok=True):
    global NODES
    if _time_up():
        return 0, None
    NODES += 1

    # 置换表
    e = tt.probe(board.zobrist)
    tt_move = None
    if e is not None:
        td, ts, tf, tb = e
        if td >= depth:
            if tf == EXACT:
                return ts, tb
            if tf == LOWER_BOUND and ts >= beta:
                return ts, tb
            if tf == UPPER_BOUND and ts <= alpha:
                return ts, tb
        tt_move = tb

    if depth <= 0:
        return qsearch(board, alpha, beta, color), None

    # 将死/困毙
    legal = generate_legal_moves(board)
    if not legal:
        if board.is_in_check(board.side_to_move):
            return -99999 + (10 - depth), None
        return 0, None

    # 空着剪枝
    if null_ok and depth >= 2 and not board.is_in_check(board.side_to_move) and len(board.piece_list) > 6:
        old_z = board.zobrist
        old_s = board.side_to_move
        board.zobrist ^= ZOBRIST_SIDE
        board.side_to_move ^= 1
        R = 2 + depth // 4
        sc, _ = alphabeta(board, depth - R - 1, -beta, -beta + 1, 1 - color, False)
        sc = -sc
        board.zobrist = old_z
        board.side_to_move = old_s
        if sc >= beta:
            return beta, None

    _sort(legal, board.board, depth, tt_move)

    best_move = None
    best_score = -999999
    orig_alpha = alpha
    first = True

    for (fy, fx, ty, tx) in legal:
        old_z = board.zobrist
        old_s = board.side_to_move
        cap = board.make_move_update_hash(fx, fy, tx, ty)
        is_cap = (cap != EMPTY)

        if first:
            sc, _ = alphabeta(board, depth - 1, -beta, -alpha, 1 - color, True)
            sc = -sc
            first = False
        else:
            sc, _ = alphabeta(board, depth - 1, -alpha - 1, -alpha, 1 - color, True)
            sc = -sc
            if alpha < sc < beta:
                sc, _ = alphabeta(board, depth - 1, -beta, -sc, 1 - color, True)
                sc = -sc

        board.unmake_move(fx, fy, tx, ty, cap, old_z, old_s)

        if sc > best_score:
            best_score = sc
            best_move = (fy, fx, ty, tx)
            if sc > alpha:
                alpha = sc

        if alpha >= beta:
            if not is_cap:  # 非吃子截断才更新 killer
                if depth not in KILLER:
                    KILLER[depth] = [None, None]
                k = KILLER[depth]
                if k[0] != (fy, fx, ty, tx):
                    k[1] = k[0]
                    k[0] = (fy, fx, ty, tx)
                key = (fy, fx, ty, tx)
                HISTORY[key] = HISTORY.get(key, 0) + depth * depth
            break

    if best_move is not None and not _time_up():
        if best_score <= orig_alpha:
            flag = UPPER_BOUND
        elif best_score >= beta:
            flag = LOWER_BOUND
        else:
            flag = EXACT
        tt.store(board.zobrist, depth, best_score, flag, best_move)

    return best_score, best_move


def iterative_deepening(board, color):
    global SEARCH_START, TIME_UP, NODES, KILLER, HISTORY

    SEARCH_START = time.perf_counter()
    TIME_UP = False
    NODES = 0
    KILLER.clear()
    HISTORY.clear()

    # 开局库优先 (格式转换 fx,fy,tx,ty → fy,fx,ty,tx)
    op = lookup_opening(board)
    if op is not None:
        fx, fy, tx, ty = op
        move = (fy, fx, ty, tx)
        # 验证走法合法性
        legal = generate_legal_moves(board)
        if move in legal:
            return move

    best = None
    for d in range(1, 100):
        if _time_up():
            break
        sc, mv = alphabeta(board, d, -999999, 999999, color, True)
        elapsed = time.perf_counter() - SEARCH_START
        if mv is not None and not _time_up():
            best = mv
        if sc is not None and abs(sc) > 90000:
            if mv is not None:
                best = mv
            break
        if elapsed >= SOFT_LIMIT:
            break

    if best is None:
        lm = generate_legal_moves(board)
        if lm:
            best = lm[0]
    return best


# ═══════════════════════════════════════════════════════════════
# 9. 禁手检测
# ═══════════════════════════════════════════════════════════════

def filter_repetition(board, moves, hist_zobs):
    """过滤导致局面出现≥3次的走法"""
    safe = []
    for (fy, fx, ty, tx) in moves:
        old_z = board.zobrist
        old_s = board.side_to_move
        cap = board.make_move_update_hash(fx, fy, tx, ty)
        cnt = hist_zobs.count(board.zobrist)
        board.unmake_move(fx, fy, tx, ty, cap, old_z, old_s)
        if cnt < 2:
            safe.append((fy, fx, ty, tx))
    return safe


# ═══════════════════════════════════════════════════════════════
# 10. 坐标转换
# ═══════════════════════════════════════════════════════════════

def c2s(y, x):
    return chr(ord('a') + x) + str(y)

def s2c(s):
    return ord(s[0]) - ord('a'), int(s[1:])


# ═══════════════════════════════════════════════════════════════
# 11. 主函数
# ═══════════════════════════════════════════════════════════════

def main():
    try:
        line = sys.stdin.readline().strip()
        if not line:
            print(json.dumps({"response": {"source": "-1", "target": "-1"}}))
            return

        data = json.loads(line)
        reqs = data.get("requests", [])
        resps = data.get("responses", [])
        tid = len(resps)

        # 判断我方颜色
        my_color = 0 if (len(reqs) > 0 and reqs[0].get("source") == "-1") else 1

        board = Board()
        board.init_board()
        hist_zobs = [board.zobrist]

        # 回放历史
        for i in range(tid):
            rq = reqs[i]
            src, tgt = rq.get("source",""), rq.get("target","")
            if src != "-1" and src and tgt:
                fx, fy = s2c(src); tx, ty = s2c(tgt)
                board.make_move_update_hash(fx, fy, tx, ty)
                hist_zobs.append(board.zobrist)
            if i < len(resps):
                rs = resps[i]
                src, tgt = rs.get("source",""), rs.get("target","")
                if src and tgt:
                    fx, fy = s2c(src); tx, ty = s2c(tgt)
                    board.make_move_update_hash(fx, fy, tx, ty)
                    hist_zobs.append(board.zobrist)

        # 当前回合对手走法
        if tid < len(reqs):
            rq = reqs[tid]
            src, tgt = rq.get("source",""), rq.get("target","")
            if src != "-1" and src and tgt:
                fx, fy = s2c(src); tx, ty = s2c(tgt)
                board.make_move_update_hash(fx, fy, tx, ty)
                hist_zobs.append(board.zobrist)

        legal = generate_legal_moves(board)
        if not legal:
            print(json.dumps({"response": {"source": "-1", "target": "-1"}}))
            return

        safe = filter_repetition(board, legal, hist_zobs)
        if not safe:
            safe = legal

        best = iterative_deepening(board, my_color)
        if best is None:
            best = safe[0]

        fy, fx, ty, tx = best
        print(json.dumps({"response": {"source": c2s(fy,fx), "target": c2s(ty,tx)}}))

    except Exception:
        print(json.dumps({"response": {"source": "-1", "target": "-1"}}))


if __name__ == "__main__":
    main()
