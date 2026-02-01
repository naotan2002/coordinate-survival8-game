import streamlit as st
import random
import pandas as pd
import os

# --- 定数設定 ---
RANKING_FILE = "ranking.csv"
MAX_DISTANCE = 100
BASE_COST = 5
MOVE_LIMIT = 15

# --- クラス定義：敵基地 ---
class EnemyBase:
    def __init__(self, coordinate, rank_name):
        self.coordinate = coordinate
        self.rank_name = rank_name
        self.is_active = True
        
        # 攻撃が届く範囲(射程)を3～8の間でランダムに決定
        self.attack_range = random.randint(3, 8)

        # ランクに応じたパラメータ設定
        if rank_name == "要塞(強)":
            self.loot_fuel = 60
            self.attack_power = 50
        elif rank_name == "駐屯地(中)":
            self.loot_fuel = 40
            self.attack_power = 30
        else: # 監視塔(小)
            self.loot_fuel = 20
            self.attack_power = 15

    def calculate_damage(self, player_x):
        """プレイヤーとの距離からダメージを計算する"""
        distance = abs(self.coordinate - player_x)

        if distance == 0:
            return 0

        # 射程内ならダメージ計算
        if distance < self.attack_range:
            # ダメージ計算式を分割して記述
            power = self.attack_power
            decay = 2 ** (distance - 1)
            damage_cap = power // decay
        else:
            damage_cap = 0

        if damage_cap >= 1:
            return random.randint(1, damage_cap)
        else:
            return 0

    def get_info(self):
        return f"[{self.rank_name} @ X={self.coordinate}]"

# --- ステート初期化関数 ---
def init_game(full_reset=False):
    """ゲームの変数を初期化する"""
    if full_reset:
        st.session_state.fuel = 100
        st.session_state.grand_total_score = 0
        st.session_state.stage_num = 1
        st.session_state.logs = []
        add_log("=== 新規ゲーム開始 ===")

    # ステージごとの初期化
    st.session_state.current_x = 0
    st.session_state.stage_damage_taken = 0
    st.session_state.stage_looted_fuel = 0
    st.session_state.game_state = "playing" 
    
    # 敵の生成ロジック
    enemies = []
    ranks = ["要塞(強)", "駐屯地(中)", "監視塔(小)"]
    stage_num = st.session_state.stage_num
    base_count = 3
    difficulty_add = (stage_num - 1) // 2 
    
    count_first = random.randint(base_count, base_count + 2) + difficulty_add
    # 安全にsampleを取るためにminを使用
    sample_size_1 = min(50, count_first)
    locs_first = random.sample(range(1, 51), sample_size_1)
    
    count_second = random.randint(base_count, base_count + 2) + difficulty_add
    sample_size_2 = min(50, count_second)
    locs_second = random.sample(range(51, 101), sample_size_2)
    
    for loc in locs_first + locs_second:
        rank = random.choice(ranks)
        enemies.append(EnemyBase(loc, rank))
    
    st.session_state.enemies = enemies
    st.session_state.total_possible_fuel = sum(e.loot_fuel for e in enemies)
    
    add_log(f"STAGE {stage_num} 開始！ 敵基地数: {len(enemies)}箇所")

def add_log(message):
    if 'logs' not in st.session_state:
        st.session_state.logs = []
    st.session_state.logs.insert(0, message)

# --- ランキング処理関数 ---
def load_ranking():
    if os.path.exists(RANKING_FILE):
        try:
            return pd.read_csv(RANKING_FILE)
        except:
            return pd.DataFrame(columns=["Name", "Stage", "Score"])
    else:
        return pd.DataFrame(columns=["Name", "Stage", "Score"])

def save_score(name, stage, score):
    df = load_ranking()
    new_data = {"Name": name, "Stage": stage, "Score": score}
    new_record = pd.DataFrame([new_data])
    df = pd.concat([df, new_record], ignore_index=True)
    
    # スコア順にソート
    df = df.sort_values(by="Score", ascending=False).reset_index(drop=True)
    
    # CSV保存
    df.to_csv(RANKING_FILE, index=False)
    return df

# --- ゲームロジック ---
def process_turn(move):
    current_x = st.session_state.current_x
    fuel = st.session_state.fuel
    
    add_log(f"--- 移動: {move} ---")

    # 移動
    current_x += move
    if current_x < 0:
        current_x = 0
        add_log("これ以上戻れません (X=0)")
    
    st.session_state.current_x = current_x

    # コスト計算
    move_cost = BASE_COST + abs(move)
    fuel -= move_cost
    
    if fuel <= 0:
        trigger_game_over("燃料切れ (移動中)")
        return

    # 敵との接触
    active_enemies = [e for e in st.session_state.enemies if e.is_active]
    turn_damage = 0
    
    for enemy in active_enemies:
        dist = abs(current_x - enemy.coordinate)
        if dist == 0:
            loot = enemy.loot_fuel