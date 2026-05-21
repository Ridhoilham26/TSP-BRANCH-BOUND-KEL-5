import numpy as np
import heapq
import math

# ==========================================
# 1. LOGIKA GEOGRAFIS (HAVERSINE)
# ==========================================

def calculate_haversine(lat1, lon1, lat2, lon2):
    """Menghitung jarak antara dua koordinat dalam KM"""
    R = 6371.0 # Radius bumi
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def create_distance_matrix(locations):
    """Mengubah daftar koordinat menjadi matriks jarak N x N"""
    n = len(locations)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                matrix[i][j] = calculate_haversine(
                    locations[i]['lat'], locations[i]['lon'],
                    locations[j]['lat'], locations[j]['lon']
                )
    return np.array(matrix, dtype=float)

# ==========================================
# 2. STRUKTUR DATA NODE (STATE SPACE TREE)
# ==========================================

class Node:
    """Representasi simpul dalam pohon ruang status [cite: 45]"""
    def __init__(self, matrix, cost, path, level):
        self.matrix = matrix.copy() 
        self.cost = cost           # Nilai ambang bawah (Lower Bound) [cite: 46]
        self.path = path           # Urutan rute sementara
        self.level = level         

    def __lt__(self, other):
        return self.cost < other.cost

# ==========================================
# 3. ALGORITMA BRANCH AND BOUND
# ==========================================

class TSPBranchBound:
    """Algoritma untuk mencari rute teknisi WiFi paling efisien [cite: 44, 106]"""
    def __init__(self, dist_matrix):
        self.matrix = dist_matrix
        self.n = len(dist_matrix)
        self.final_path = []
        self.min_cost = float('inf')

    def reduce_matrix(self, matrix):
        """Melakukan reduksi baris dan kolom untuk mendapatkan cost reduction"""
        reduction_cost = 0
        # Reduksi Baris
        for i in range(len(matrix)):
            row_min = np.min(matrix[i][matrix[i] < float('inf')], initial=float('inf'))
            if row_min != float('inf') and row_min != 0:
                reduction_cost += row_min
                matrix[i] -= row_min
        
        # Reduksi Kolom
        for j in range(len(matrix)):
            col_min = np.min(matrix[:, j][matrix[:, j] < float('inf')], initial=float('inf'))
            if col_min != float('inf') and col_min != 0:
                reduction_cost += col_min
                matrix[:, j] -= col_min
        return reduction_cost

    def solve(self):
        root_matrix = self.matrix.copy()
        np.fill_diagonal(root_matrix, float('inf'))
        
        initial_cost = self.reduce_matrix(root_matrix)
        root = Node(root_matrix, initial_cost, [0], 0)
        
        pq = [root] # Best-First Search menggunakan Priority Queue
        
        while pq:
            current_node = heapq.heappop(pq)
            
            # Pruning: Abaikan cabang jika cost sudah melebihi rute terbaik [cite: 44]
            if current_node.cost >= self.min_cost:
                continue
                
            # Jika sudah mengunjungi semua titik pelanggan
            if current_node.level == self.n - 1:
                last_node = current_node.path[-1]
                distance_back_to_start = self.matrix[last_node][0] 
                total_cost = current_node.cost + distance_back_to_start
                
                if total_cost < self.min_cost:
                    self.min_cost = total_cost
                    self.final_path = current_node.path + [0]
                continue
            
            # Branching: Eksplorasi lokasi berikutnya
            for j in range(self.n):
                i = current_node.path[-1]
                if current_node.matrix[i][j] != float('inf'):
                    new_matrix = current_node.matrix.copy()
                    travel_cost = current_node.matrix[i][j]
                    
                    # Menutup rute yang sudah dilewati
                    new_matrix[i, :] = float('inf')
                    new_matrix[:, j] = float('inf')
                    
                    # Mencegah kembali ke kantor pusat (indeks 0) terlalu dini
                    if current_node.level < self.n - 2:
                        new_matrix[j, 0] = float('inf')
                    
                    new_reduction = self.reduce_matrix(new_matrix)
                    new_cost = current_node.cost + travel_cost + new_reduction
                    
                    if new_cost < self.min_cost:
                        new_node = Node(new_matrix, new_cost, current_node.path + [j], current_node.level + 1)
                        heapq.heappush(pq, new_node)
        
        return self.final_path, self.min_cost

# ==========================================
# 4. EKSEKUSI DATA (CONTOH DAERAH MADIUN)
# ==========================================

if __name__ == "__main__":
    # Indeks 0 harus Kantor Pusat sesuai SKPL [cite: 43, 64]
    data_lokasi = [
        {'nama': 'Kantor Pusat WiFi', 'lat': -7.625851, 'lon': 111.533141},
        {'nama': 'Pelanggan 1 (Budi) Dr Sutomo', 'lat': -7.624872, 'lon': 111.524157},
        {'nama': 'pelanggan 2 (Salam) Progo', 'lat': -7.636792, 'lon': 111.519067},
        {'nama': 'Pelanggan 3 (Siti) Mayjend Sungkono', 'lat': -7.630888, 'lon': 111.512885},
        {'nama': 'Pelanggan 4 (Andi) Agus Salim', 'lat': -7.636545, 'lon': 111.517606},
        {'nama': 'Pelanggan 5 (Rosyid) Kejuron', 'lat' : -7.636730, 'lon' : 111.520093}
    ]   

    print("--- Mengolah Data Lokasi ---")
    matrix = create_distance_matrix(data_lokasi)
    
    print("--- Memulai Optimasi Rute (Branch and Bound) ---")
    solver = TSPBranchBound(matrix)
    rute_indeks, total_jarak = solver.solve()

    # Output Hasil
    rute_nama = [data_lokasi[i]['nama'] for i in rute_indeks]
    print("\n[HASIL OPTIMASI]")
    print(f"Urutan Rute  : {' -> '.join(rute_nama)}")
    print(f"Total Jarak  : {total_jarak:.2f} km")
    print(f"Status       : Solusi Optimal Global Ditemukan ")