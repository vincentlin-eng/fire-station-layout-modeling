
"""
B 题 城市消防站的布局问题 —— 完整求解程序（运行方法见附录 2）

单位约定（来自附件说明）：比例 1:100000，坐标单位为 mm，1 mm = 100 m。
所以 8 分钟 × 60 km/h = 8 km = 80 个坐标单位。程序内部一律用坐标单位（mm）计算，
打印时乘 100 换成米，除以 10 换成分钟（车速 1 km/min，即 10 mm/min）。
"""

import math
import itertools
import xlrd
import matplotlib.pyplot as plt

XLS_FILE = "附件.xls"
R = 80.0                      # 覆盖半径：8 km = 80 mm
OLD = (1, 2, 3, 4)            # 现有 4 个消防站

# 让图中的中文正常显示（macOS / Windows 常见中文字体，按顺序尝试）
plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti TC", "SimHei",
                                   "Microsoft YaHei", "Arial Unicode MS"]
# 保证负号正常显示
plt.rcParams["axes.unicode_minus"] = False


# =====================================================================
# 0. 读取附件
# =====================================================================
def read_data(path):
    """返回 xy{节点:(x,y)}、w{节点:发案次数}、edges[(起点,终点), ...]"""
    book = xlrd.open_workbook(path)
    sheet1, sheet2 = book.sheet_by_index(0), book.sheet_by_index(1)
    xy, w = {}, {}

    for r in range(sheet1.nrows):
        row = sheet1.row_values(r)
        try:                                  # 表头、说明文字转不成数字，直接跳过
            i = int(row[0])
            xy[i] = (float(row[1]), float(row[2]))
            w[i] = float(row[3])
        except (ValueError, TypeError):
            pass

    edges = []
    for r in range(sheet2.nrows):
        row = sheet2.row_values(r)
        try:
            edges.append((int(row[0]), int(row[1])))
        except (ValueError, TypeError):
            pass
    return xy, w, edges


xy, w, edges = read_data(XLS_FILE)
N = sorted(xy)                        # 节点 1..92
W_SUM = sum(w.values())               # 发案次数总和 124.5


# =====================================================================
# 1. Floyd 算法求任意两点最短路
# =====================================================================
def edge_len(a, b):
    """边长 = 两端点的直线距离（mm）"""
    return math.dist(xy[a], xy[b])


def floyd():
    INF = float("inf")

    # 初始化距离表格
    d = {}
    for i in N:
        d[i] = {}
        for j in N:
            if i == j:
                d[i][j] = 0.0
            else:
                d[i][j] = INF

    for a, b in edges:                # 道路按双向处理
        L = edge_len(a, b)
        d[a][b] = d[b][a] = min(d[a][b], L)

    # Floyd算法核心
    for k in N:                       # 依次允许经过中间点 k
        for i in N:
            for j in N:
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d


d = floyd()

# 检验连通性：Floyd 算完后，如果任意两个路口之间都有路可走，距离表里就不会剩下无穷大
unreachable_pairs = 0
for i in N:
    for j in N:
        if d[i][j] == float("inf"):
            unreachable_pairs = unreachable_pairs + 1
print(f"距离矩阵中无法到达的点对：{unreachable_pairs} 个（0 表示全网连通）")


# ---------------- 通用评价函数 ----------------
def nearest(S):
    """每个节点由哪个站出警：选最短路距离最近的站；距离相同时选编号小的站。
    返回字典 owner，owner[j] = 负责 j 号节点的站。"""
    owner = {}
    for j in N:                          # 对每个节点 j
        best_s = None                    # 目前找到的最近消防站
        best_dist = float("inf")         # 目前找到的最短距离
        for s in S:                      # 逐个比较每个消防站到 j 的距离
            dist = d[s][j]
            if dist < best_dist:                          # 更近，换成这个站
                best_s = s
                best_dist = dist
            elif dist == best_dist and s < best_s:        # 一样近，选编号小的
                best_s = s
        owner[j] = best_s
    return owner


def evaluate(S, radius=R, weight=None):
    """
    回答这样的一组消防站布局合不合适

    评价一组站 S，返回三个结果：
    miss：出警距离超过 radius 的节点（8 分钟内到不了）
    far ：所有节点中最大的出警距离（mm）
    wavg：按发案次数加权的平均出警距离（mm）
    weight 不传时用发案次数 w 作权重。"""

    if weight is None:
        weight = w

    # 1. 每个节点的出警距离 = 离它最近的那个站的最短路距离
    # 记录每个节点出警的距离
    m = {}
    for j in N:
        m[j] = float("inf")
        for s in S:
            if d[s][j] < m[j]:
                m[j] = d[s][j]

    # 2. 找出8分钟到不了的路口（1e-9 是防止小数误差把刚好等于 80 的判成超时）
    # radius 是8分钟警车可以到达的路程
    miss = []
    for j in N:
        if m[j] > radius + 1e-9:
            miss.append(j)

    # 3. 最大出警距离
    far = 0.0
    for j in N:
        if m[j] > far:
            far = m[j]

    # 4. 加权平均出警距离 = sum(权重 × 出警距离) / sum(权重)
    # 发案多的路口离站更近，才更有价值， 因此需要引入权重
    total = 0.0
    weight_sum = 0.0

    for j in N:
        total += weight[j] * m[j]
        weight_sum += weight[j]
    wavg = total / weight_sum

    return miss, far, wavg

def print_zones(title, S):
    """
    分析用途函数
    打印每个站的管辖情况（论文表 2 用）
    """
    owner = nearest(S)
    print(f"\n{title}：站点 {list(S)}")
    print("  站   节点数  可达  最远/m  加权平均/m  发案占比  管辖节点")
    for s in S:
        # 这个站管辖的节点
        zone = []
        for j in N:
            if owner[j] == s:
                zone.append(j)

        ws = 0.0          # 管辖区发案次数之和
        far = 0.0         # 管辖区内最远的出警距离
        ok = 0            # 8 分钟内能到的节点个数
        total = 0.0       # sum(发案次数 × 出警距离)，用来算加权平均
        for j in zone:
            ws += w[j]      # w 是记录每一个节点发案次数的dictionary

            if d[s][j] > far:
                far = d[s][j]

            if d[s][j] <= R + 1e-9:
                ok = ok + 1
            total += w[j] * d[s][j]
        avg = total / ws  # 管辖区的加权平均出警距离

        # 打印一行：:<4 是左对齐占 4 格，:>7.0f 是右对齐占 7 格、不留小数；
        # 距离乘 100 把 mm 换成米
        print(f"  {s:<4} {len(zone):>5} {ok:>5} {far*100:>7.0f} {avg*100:>10.0f}"
              f" {ws/W_SUM*100:>8.1f}%  {zone}")
    miss, far, wavg = evaluate(S)
    print(f"  合计：覆盖 {92-len(miss)}/92，未覆盖 {miss}，"
          f"最远 {far*100:.0f} m（{far/10:.2f} min），加权平均 {wavg*100:.0f} m")


# =====================================================================
# 问题 1：交通网络图
# =====================================================================
print(f"节点 {len(N)} 个，道路 {len(edges)} 条，"
      f"总里程 {sum(edge_len(a, b) for a, b in edges)/10:.1f} km，"
      f"发案合计 {W_SUM}")

# 辅助函数
def draw_base(ax):
    # 画路
    for a, b in edges:
        ax.plot([xy[a][0], xy[b][0]], [xy[a][1], xy[b][1]], color="#bbbbbb", lw=0.8, zorder=1)
    ax.set_aspect("equal")
    ax.set_xlabel("X / mm（1 mm = 100 m）")
    ax.set_ylabel("Y / mm")


# 主程序
fig, ax = plt.subplots(figsize=(10, 6))     # 准备空白画布
draw_base(ax)

# 画每一个地点
for i in N:
    x = xy[i][0]
    y = xy[i][1]

    if i in OLD:    # 如果这个点是消防站
        size = 60
        color = "k"
        shape = "s" # square
    else:
        size = 18
        color = "#4c72b0" # 蓝色
        shape = "o" # circle

    # 画这个点
    ax.scatter(x, y, s = size, c = color, marker = shape, zorder = 2)

    # 在点旁边编号
    ax.annotate(str(i), (x, y), fontsize = 7, xytext = (2, 2), textcoords = "offset points")


ax.set_title("A 市交通网络图（黑色方块为现有消防站）")
fig.savefig("fig1_network.png", dpi=200, bbox_inches="tight")
plt.close(fig)


# =====================================================================
# 问题 2：按最短路最近划分管辖范围
# =====================================================================
print_zones("问题2 现有布局", OLD)


def draw_zones(S, title, fname):
    """画管辖范围图：每个站一种颜色，路口涂成负责它的站的颜色，超时路口套黑圈"""
    owner = nearest(S)                # 每个路口归哪个站
    miss = evaluate(S)[0]             # 8 分钟到不了的路口
    colors = plt.cm.tab10.colors      # 10 种颜色

    fig, ax = plt.subplots(figsize=(10, 6))
    draw_base(ax)                     # 第 1 层：道路

    # 第 2、3 层：路口
    for j in N:
        x = xy[j][0]
        y = xy[j][1]

        station = owner[j]            # 负责 j 的站
        k = S.index(station)          # 这个站在 S 里排第几
        c = colors[k]                 # 用第 k 种颜色

        ax.scatter(x, y, s=22, color=c, zorder=2)          # 彩色小圆点
        ax.annotate(str(j), (x, y), fontsize=7,
                    xytext=(2, 2), textcoords="offset points")

        if j in miss:                 # 超时路口：外面套一个空心黑圈
            ax.scatter(x, y, s=160, facecolors="none", edgecolors="k",
                       lw=1.5, zorder=3)

    # 第 4 层：消防站（大五角星）
    for k in range(len(S)):
        s = S[k]                      # 第 k 个站的站号
        x = xy[s][0]
        y = xy[s][1]
        ax.scatter(x, y, s=150, marker="*", color=colors[k],
                   edgecolors="k", zorder=4, label=f"站 {s}")

    ax.legend(loc="lower right", fontsize=8)   # 右下角图例
    ax.set_title(title)
    fig.savefig(fname, dpi=200, bbox_inches="tight")
    plt.close(fig)


draw_zones(list(OLD), "现有四站的管辖范围（黑圈为 8 分钟内不可达节点）", "fig2_zones.png")


# =====================================================================
# 问题 3：重新布局
# 思路：用一个整数的二进制位记录“在某个点建站，8 分钟内能覆盖哪些路口”：
#       从右往左数第 j 位是 1，表示能覆盖 j 号路口（这个整数叫“覆盖位图”）。
#       几个站合起来能覆盖哪些路口，就是把它们的位图做“按位或” |。
#       合并后 92 位全是 1，就是全覆盖。
#       用位运算而不用集合，是因为要检查几百万个组合，位运算快得多（实测约 8 倍）。
# =====================================================================
def build_coverage_bitmasks(radius):
    """给每个站点生成覆盖位图：第 node 位是 1，表示在 radius 内能到达 node 号路口"""
    coverage_bitmask_of_station = {}
    for station in N:
        bitmask = 0
        for node in N:
            if d[station][node] <= radius + 1e-9:
                # 1 << (node - 1) 是只有第 node 位为 1 的数；用 | 并进来，相当于“勾上” node 号路口
                # 减 1 是因为路口从 1 号开始编，二进制位从第 0 位开始数
                bitmask = bitmask | (1 << (node - 1))
        coverage_bitmask_of_station[station] = bitmask
    return coverage_bitmask_of_station


# 92 位全是 1，表示“全部路口都被覆盖”（和十进制 1000 - 1 = 999 一个道理）
ALL_NODES_BITMASK = (1 << len(N)) - 1
coverage_bitmask_of_station = build_coverage_bitmasks(R)


def combined_coverage_bitmask(stations):
    """一组站合起来能覆盖的路口：把各站的覆盖位图“按位或”合并"""
    combined_bitmask = 0
    for station in stations:
        combined_bitmask = combined_bitmask | coverage_bitmask_of_station[station]
    return combined_bitmask


def covers_all_nodes(stations):
    """这组站能否在 8 分钟内覆盖全部 92 个路口"""
    return combined_coverage_bitmask(stations) == ALL_NODES_BITMASK


# ---- 3.1 探究最少需要几个站可以在8分钟之内覆盖所有的站点？站数从 1 开始，枚举全部组合 ----
# 这里不考虑已建的站
minimum_station_count = None
for station_count in range(1, 5):
    found_full_coverage = False

    all_combinations = itertools.combinations(N, station_count)     # 从 92 个路口里选 station_count 个的所有选法
    for stations in all_combinations:
        if covers_all_nodes(stations):
            found_full_coverage = True
            break                                                # 找到一个就够了, 终止内层循环

    if found_full_coverage:
        result_text = "存在"
    else:
        result_text = "不存在"
    print(f"p={station_count}：C(92,{station_count})={math.comb(92, station_count)} 个组合，"
          f"{result_text}全覆盖方案")

    if found_full_coverage:
        minimum_station_count = station_count
        break       # 找到后，终止外层循环

# ---- 3.2 方案 A：保留原 4 站，最少新增几个站？ ----
old_stations = list(OLD)

# 新站候选：除原站以外的 88 个路口
candidate_nodes = []
for node in N:
    if node not in old_stations:
        candidate_nodes.append(node)

# 从新增 1 个站开始试，找到可行组合就停；可行组合全部收集起来，后面再挑最好的
feasible_additions = []
for added_count in range(1, 4):
    feasible_additions = []
    for new_stations in itertools.combinations(candidate_nodes, added_count):
        stations = old_stations + list(new_stations)             # 原站 + 新站
        if covers_all_nodes(stations):
            feasible_additions.append(new_stations)
    print(f"保留原站、新增 {added_count} 站：C(88,{added_count})={math.comb(88, added_count)} 个组合，"
          f"可行 {len(feasible_additions)} 个")
    if feasible_additions:
        break       #找到可行组合，停止循环


def plan_a_ranking_key(new_stations):
    """方案 A 的排序依据（都是越小越好）：
    先比最远出警距离；最远出警距离一样，再比加权平均出警距离。
    round(..., 6) 是为了让本来相等、只因小数误差差一点点的距离被当成相等。"""
    stations = old_stations + list(new_stations)
    missed_nodes, farthest_distance, weighted_average_distance = evaluate(stations)     # 打分
    return (round(farthest_distance, 6), weighted_average_distance)     # 成绩单


feasible_additions.sort(key=plan_a_ranking_key)     # 按上面的依据从好到差排序
print("  全部可行新增组合（按 最远出警 -> 加权平均 排序）：")
for new_stations in feasible_additions:
    stations = old_stations + list(new_stations)
    missed_nodes, farthest_distance, weighted_average_distance = evaluate(stations)
    print(f"    {new_stations}  最远 {farthest_distance*100:.0f} m  "
          f"加权平均 {weighted_average_distance*100:.0f} m")

best_new_stations = feasible_additions[0]           # 排第一的就是最好的
PLAN_A = old_stations + list(best_new_stations)
print_zones("方案A (新增消防站点)", PLAN_A)

# ---- 3.3 方案 B：完全重新选址，最少站数个站，枚举全部组合 ----
feasible_full_relocations = []
for stations in itertools.combinations(N, minimum_station_count):
    if covers_all_nodes(stations):
        feasible_full_relocations.append(stations)
print(f"\n完全重新选址 {minimum_station_count} 站：C(92,{minimum_station_count})="
      f"{math.comb(92, minimum_station_count)} 个组合，全覆盖 {len(feasible_full_relocations)} 个")

# 在全覆盖的组合里，选加权平均出警距离最小的
PLAN_B = None
best_weighted_average = float("inf")
for stations in feasible_full_relocations:
    weighted_average_distance = evaluate(stations)[2]
    if weighted_average_distance < best_weighted_average:
        best_weighted_average = weighted_average_distance
        PLAN_B = stations
print_zones("方案B（完全重新选址、加权平均最小）", PLAN_B)

draw_zones(PLAN_A, f"方案A：保留原站并新增 {best_new_stations[0]}、{best_new_stations[1]} 号站",
           "fig3_planA.png")


# =====================================================================
# 灵敏度分析
# =====================================================================
print("\n表4 覆盖半径变化（覆盖节点数 / 按发案加权的覆盖率）")
plans = {"现状": OLD, "方案A": PLAN_A, "方案B": PLAN_B}
radii = [60, 65, 70, 75, 80, 85, 90]
for r in radii:
    line = f"  R={r*100:>5.0f} m"
    for name, S in plans.items():
        miss = evaluate(S, radius=r)[0]
        cov_w = (W_SUM - sum(w[j] for j in miss)) / W_SUM * 100
        line += f"   {name} {92-len(miss)}/92（{cov_w:.1f}%）"
    print(line)

print("\n车速变化（8 分钟车程对应的半径）")
for v in (40, 50, 60, 70):
    r = v * 8 / 60 * 10                                  # km → mm
    line = f"  {v} km/h → {r*100:.0f} m"
    for name, S in plans.items():
        line += f"   {name} {92-len(evaluate(S, radius=r)[0])}/92"
    print(line)

print("\n权重口径：发案加权 vs 等权")
equal = {j: 1.0 for j in N}
print(f"  现状加权平均：发案加权 {evaluate(OLD)[2]*100:.0f} m，等权 {evaluate(OLD, weight=equal)[2]*100:.0f} m")
# 把方案 A 的第二个排序依据换成“等权平均”，看选出的新增站会不会变
best_equal_weight_additions = None
best_equal_weight_key = None
for new_stations in feasible_additions:
    stations = old_stations + list(new_stations)
    farthest_distance = evaluate(stations)[1]
    equal_weight_average = evaluate(stations, weight=equal)[2]
    ranking_key = (round(farthest_distance, 6), equal_weight_average)
    if best_equal_weight_key is None or ranking_key < best_equal_weight_key:
        best_equal_weight_key = ranking_key
        best_equal_weight_additions = new_stations
print(f"  等权时方案A选出的新增站：{best_equal_weight_additions}")

print("\n图已保存：fig1_network.png  fig2_zones.png  fig3_planA.png")
