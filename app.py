from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from db_config import get_db_connection
import numpy as np
import math
import time
import json

app = Flask(__name__)
app.secret_key = 'rahasia_uas_trpl'

# ─────────────────────────────────────────────
#  ALGORITMA TSP — BRANCH & BOUND
#  Rumus dari jurnal: c(d) = c(b) + a(i,j) + r
# ─────────────────────────────────────────────

def haversine(coord1, coord2):
    """Hitung jarak (km) antara dua koordinat menggunakan formula Haversine."""
    R = 6371.0
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * \
        math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def get_cost_matrix(coords):
    """Bangun matriks biaya N×N; diagonal = inf."""
    n = len(coords)
    matrix = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if i == j:
                matrix[i, j] = np.inf
            else:
                matrix[i, j] = haversine(coords[i], coords[j])
    return matrix

def reduce_matrix(matrix):
    """Reduksi baris lalu kolom; kembalikan (matriks_tereduksi, total_reduksi)."""
    n = len(matrix)
    row_reduction = 0
    col_reduction = 0
    reduced_matrix = matrix.copy()

    # 1. Reduksi Baris
    for i in range(n):
        row = reduced_matrix[i, :]
        valid = row[row != np.inf]
        if len(valid) == 0:
            continue
        min_val = np.min(valid)
        if min_val > 0:
            row_reduction += min_val
            reduced_matrix[i, :] -= min_val

    # 2. Reduksi Kolom
    for j in range(n):
        col = reduced_matrix[:, j]
        valid = col[col != np.inf]
        if len(valid) == 0:
            continue
        min_val = np.min(valid)
        if min_val > 0:
            col_reduction += min_val
            reduced_matrix[:, j] -= min_val

    return reduced_matrix, row_reduction + col_reduction

def calculate_cost(parent_matrix, row, col, parent_cost):
    """
    Hitung cost simpul tujuan: c(d) = c(b) + a(i,j) + r
    """
    matrix = parent_matrix.copy()
    cost_ij = matrix[row, col]

    # Baris i dan kolom j menjadi tak terhingga
    matrix[row, :] = np.inf
    matrix[:, col] = np.inf

    # Cegah kembali ke asal sebelum waktunya
    matrix[col, 0] = np.inf

    reduced_matrix, reduction_cost = reduce_matrix(matrix)
    current_cost = parent_cost + cost_ij + reduction_cost
    return reduced_matrix, current_cost

def solve_tsp_branch_and_bound(cost_matrix):
    """Selesaikan TSP dengan Branch & Bound, kembalikan (path, cost, stats)."""
    n = len(cost_matrix)
    reduced_init, initial_cost = reduce_matrix(cost_matrix)

    nodes_explored = 1
    nodes_pruned   = 0

    # (cost, current_node, path, matrix)
    priority_queue = [(initial_cost, 0, [0], reduced_init)]

    best_cost = np.inf
    best_path = []

    while priority_queue:
        priority_queue.sort(key=lambda x: x[0])
        cost, curr_node, path, current_matrix = priority_queue.pop(0)

        if len(path) == n:
            final_cost = cost
            if final_cost < best_cost:
                best_cost = final_cost
                best_path = path + [0]
            continue

        for next_node in range(n):
            if next_node not in path:
                nodes_explored += 1
                res_matrix, res_cost = calculate_cost(current_matrix, curr_node, next_node, cost)
                if res_cost < best_cost:
                    priority_queue.append((res_cost, next_node, path + [next_node], res_matrix))
                else:
                    nodes_pruned += 1

    tree_depth = n  # kedalaman pohon = jumlah node (termasuk depot)
    return best_path, round(best_cost, 2), nodes_explored, nodes_pruned, tree_depth


# ─────────────────────────────────────────────
#  INDEX / LOGIN PAGE
# ─────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('login.html')

# ─────────────────────────────────────────────
#  REGISTER
# ─────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nama       = request.form['nama']
        email      = request.form['email']
        password   = request.form['password']
        koordinat  = request.form['koordinat']   # "lat,lng" dari hidden input peta

        db = get_db_connection()
        cursor = db.cursor()
        try:
            query = "INSERT INTO user (nama_user, email, password, koordinat_kantor) VALUES (%s, %s, %s, %s)"
            cursor.execute(query, (nama, email, password, koordinat))
            db.commit()
            flash("Registrasi Berhasil! Silakan Login.", "success")
            return redirect(url_for('index'))
        except Exception as e:
            db.rollback()
            flash(f"Error: {e}", "danger")
        finally:
            cursor.close()
            db.close()

    return render_template('register.html')

# ─────────────────────────────────────────────
#  LOGIN
# ─────────────────────────────────────────────
@app.route('/login', methods=['POST'])
def login():
    email    = request.form.get('email')
    password = request.form.get('password')

    db = get_db_connection()
    if db:
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM user WHERE email = %s AND password = %s", (email, password))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user:
            session['user_id']          = user['id_user']
            session['nama']             = user['nama_user']
            session['koordinat_kantor'] = user['koordinat_kantor']
            return redirect(url_for('dashboard'))
        else:
            flash("Email atau password tidak sesuai!", "danger")
            return redirect(url_for('index'))

    flash("Gagal terhubung ke database!", "danger")
    return redirect(url_for('index'))

# ─────────────────────────────────────────────
#  LOGOUT
# ─────────────────────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ─────────────────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────────────────
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    db = get_db_connection()
    stats = {
        'total_pelanggan' : 0,
        'total_jarak'     : 0,
        'nodes_explored'  : 0,
        'waktu_optimasi'  : None,
        'prog_selesai'    : 0,
        'prog_sedang'     : 0,
        'prog_total'      : 0,
        'prog_pct'        : 0,
    }
    rute_preview  = []   # pelanggan pertama dalam rute (maks 5)
    aktivitas     = []

    if db:
        cursor = db.cursor(dictionary=True)

        # 1. Total pelanggan
        cursor.execute("SELECT COUNT(*) AS cnt FROM pelanggan WHERE id_user = %s", (session['user_id'],))
        row_pelanggan = cursor.fetchone()
        if row_pelanggan and row_pelanggan['cnt']:
            stats['total_pelanggan'] = row_pelanggan['cnt']

        # 2. Data hasil rute terbaru
        cursor.execute(
            "SELECT urutan_kunjungan, total_jarak, jumlah_node_eksplorasi, waktu_optimasi "
            "FROM hasil_rute WHERE id_user = %s ORDER BY waktu_optimasi DESC LIMIT 1",
            (session['user_id'],)
        )
        hasil = cursor.fetchone()
        if hasil:
            stats['total_jarak']    = float(hasil['total_jarak'])
            stats['nodes_explored'] = hasil['jumlah_node_eksplorasi']
            stats['waktu_optimasi'] = hasil['waktu_optimasi']

            urutan_all = json.loads(hasil['urutan_kunjungan'])
            pelanggan_nodes = [n for n in urutan_all if not n.get('is_depot')]
            stats['prog_total']   = len(pelanggan_nodes)
            stats['prog_selesai'] = sum(1 for n in pelanggan_nodes if n.get('status') == 'selesai')
            stats['prog_sedang']  = sum(1 for n in pelanggan_nodes if n.get('status') == 'sedang')
            if stats['prog_total'] > 0:
                stats['prog_pct'] = round(stats['prog_selesai'] / stats['prog_total'] * 100)

            # Preview: 5 pelanggan pertama dalam rute optimal
            rute_preview = pelanggan_nodes[:5]

            # Aktivitas: dari rute terbaru
            aktivitas.append({
                'ikon' : 'dot-blue',
                'teks' : f"Rute dihitung ulang ({stats['prog_total']} titik)",
                'waktu': hasil['waktu_optimasi']
            })
            if stats['prog_selesai'] > 0:
                aktivitas.append({
                    'ikon' : 'dot-green',
                    'teks' : f"{stats['prog_selesai']} tugas selesai dikunjungi",
                    'waktu': hasil['waktu_optimasi']
                })
            if stats['prog_sedang'] > 0:
                aktivitas.append({
                    'ikon' : 'dot-orange',
                    'teks' : f"{stats['prog_sedang']} titik sedang dikunjungi",
                    'waktu': hasil['waktu_optimasi']
                })

        # 3. Pelanggan terbaru (3 terakhir)
        cursor.execute(
            "SELECT nama_pelanggan, alamat_pelanggan FROM pelanggan "
            "WHERE id_user = %s ORDER BY id_pelanggan DESC LIMIT 3",
            (session['user_id'],)
        )
        for p in cursor.fetchall():
            aktivitas.append({
                'ikon' : 'dot-gray',
                'teks' : f"Pelanggan '{p['nama_pelanggan']}' ditambahkan",
                'waktu': None # You might want to add a created_at column in your pelanggan table for this
            })

        cursor.close()
        db.close()

    return render_template('dashboard.html',
                           nama=session['nama'],
                           stats=stats,
                           rute_preview=rute_preview,
                           aktivitas=aktivitas[:5])

# ─────────────────────────────────────────────
#  INPUT LOKASI (GET)
# ─────────────────────────────────────────────
@app.route('/input_lokasi')
def input_lokasi():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    db = get_db_connection()
    pelanggan_list = []
    if db:
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_pelanggan, nama_pelanggan, alamat_pelanggan, koordinat_pelanggan "
            "FROM pelanggan WHERE id_user = %s ORDER BY id_pelanggan ASC",
            (session['user_id'],)
        )
        pelanggan_list = cursor.fetchall()
        cursor.close()
        db.close()

    return render_template('input_lokasi.html',
                           nama=session['nama'],
                           koordinat_kantor=session.get('koordinat_kantor', ''),
                           pelanggan_list=pelanggan_list)

# ─────────────────────────────────────────────
#  TAMBAH PELANGGAN (POST)
# ─────────────────────────────────────────────
@app.route('/tambah_pelanggan', methods=['POST'])
def tambah_pelanggan():
    if 'user_id' not in session:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401

    nama_pelanggan = request.form.get('nama_pelanggan', '').strip()
    alamat         = request.form.get('alamat', '').strip()
    lat            = request.form.get('latitude', '').strip()
    lng            = request.form.get('longitude', '').strip()

    if not nama_pelanggan or not lat or not lng:
        flash("Nama, latitude, dan longitude wajib diisi.", "danger")
        return redirect(url_for('input_lokasi'))

    koordinat = f"{lat},{lng}"

    db = get_db_connection()
    if db:
        cursor = db.cursor()
        try:
            cursor.execute(
                "INSERT INTO pelanggan (id_user, nama_pelanggan, alamat_pelanggan, koordinat_pelanggan) "
                "VALUES (%s, %s, %s, %s)",
                (session['user_id'], nama_pelanggan, alamat, koordinat)
            )
            db.commit()
            flash(f"Pelanggan '{nama_pelanggan}' berhasil ditambahkan.", "success")
        except Exception as e:
            db.rollback()
            flash(f"Gagal menyimpan: {e}", "danger")
        finally:
            cursor.close()
            db.close()
    else:
        flash("Gagal koneksi database.", "danger")

    return redirect(url_for('input_lokasi'))

# ─────────────────────────────────────────────
#  HAPUS PELANGGAN
# ─────────────────────────────────────────────
@app.route('/hapus_pelanggan/<int:id_pelanggan>', methods=['POST'])
def hapus_pelanggan(id_pelanggan):
    if 'user_id' not in session:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401

    db = get_db_connection()
    if db:
        cursor = db.cursor()
        try:
            # Hapus hasil rute dulu (data berubah → hasil lama tidak valid)
            cursor.execute("DELETE FROM hasil_rute WHERE id_user = %s", (session['user_id'],))
            cursor.execute(
                "DELETE FROM pelanggan WHERE id_pelanggan = %s AND id_user = %s",
                (id_pelanggan, session['user_id'])
            )
            db.commit()
            flash("Pelanggan berhasil dihapus. Hasil rute direset.", "success")
        except Exception as e:
            db.rollback()
            flash(f"Gagal menghapus: {e}", "danger")
        finally:
            cursor.close()
            db.close()

    return redirect(url_for('input_lokasi'))

# ─────────────────────────────────────────────
#  RESET SEMUA PELANGGAN MILIK USER
# ─────────────────────────────────────────────
@app.route('/reset_pelanggan', methods=['POST'])
def reset_pelanggan():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    db = get_db_connection()
    if db:
        cursor = db.cursor()
        try:
            # Hapus hasil rute dan semua pelanggan
            cursor.execute("DELETE FROM hasil_rute WHERE id_user = %s", (session['user_id'],))
            cursor.execute("DELETE FROM pelanggan WHERE id_user = %s", (session['user_id'],))
            db.commit()
            flash("Semua data pelanggan & hasil rute berhasil direset.", "success")
        except Exception as e:
            db.rollback()
            flash(f"Gagal reset: {e}", "danger")
        finally:
            cursor.close()
            db.close()

    return redirect(url_for('input_lokasi'))

# ─────────────────────────────────────────────
#  VISUALISASI RUTE (GET)
# ─────────────────────────────────────────────
@app.route('/visualisasi_rute')
def visualisasi_rute():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    db = get_db_connection()
    pelanggan_list = []
    hasil_rute     = None
    if db:
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_pelanggan, nama_pelanggan, alamat_pelanggan, koordinat_pelanggan "
            "FROM pelanggan WHERE id_user = %s ORDER BY id_pelanggan ASC",
            (session['user_id'],)
        )
        pelanggan_list = cursor.fetchall()

        # Ambil hasil rute terakhir dari DB
        cursor.execute(
            "SELECT urutan_kunjungan, total_jarak, jumlah_node_eksplorasi, waktu_optimasi "
            "FROM hasil_rute WHERE id_user = %s ORDER BY waktu_optimasi DESC LIMIT 1",
            (session['user_id'],)
        )
        row = cursor.fetchone()
        if row:
            hasil_rute = {
                'urutan_kunjungan'     : json.loads(row['urutan_kunjungan']),
                'total_jarak'          : float(row['total_jarak']),
                'jumlah_node_eksplorasi': row['jumlah_node_eksplorasi'],
                'waktu_optimasi'       : str(row['waktu_optimasi'])
            }
        cursor.close()
        db.close()

    return render_template('visualisasi_rute.html',
                           nama=session['nama'],
                           koordinat_kantor=session.get('koordinat_kantor', ''),
                           pelanggan_list=pelanggan_list,
                           hasil_rute=hasil_rute)

# ─────────────────────────────────────────────
#  API OPTIMASI RUTE (POST, JSON)
# ─────────────────────────────────────────────
@app.route('/api/optimasi', methods=['POST'])
def api_optimasi():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    # Ambil koordinat kantor (depot = node 0) dari session
    koordinat_kantor = session.get('koordinat_kantor', '')
    if not koordinat_kantor:
        return jsonify({'error': 'Koordinat kantor tidak ditemukan'}), 400

    parts = koordinat_kantor.split(',')
    if len(parts) < 2:
        return jsonify({'error': 'Format koordinat kantor salah'}), 400

    depot_lat = float(parts[0].strip())
    depot_lng = float(parts[1].strip())

    # Ambil pelanggan dari database
    db = get_db_connection()
    if not db:
        return jsonify({'error': 'Gagal koneksi database'}), 500

    cursor = db.cursor(dictionary=True)
    cursor.execute(
        "SELECT id_pelanggan, nama_pelanggan, alamat_pelanggan, koordinat_pelanggan "
        "FROM pelanggan WHERE id_user = %s ORDER BY id_pelanggan ASC",
        (session['user_id'],)
    )
    pelanggan_list = cursor.fetchall()
    cursor.close()
    db.close()

    if len(pelanggan_list) < 1:
        return jsonify({'error': 'Minimal 1 pelanggan diperlukan'}), 400

    # Susun daftar node: [0]=depot, [1..n]=pelanggan
    nodes = [{
        'nama'  : 'Kantor',
        'alamat': koordinat_kantor,
        'lat'   : depot_lat,
        'lng'   : depot_lng,
        'is_depot': True
    }]
    for p in pelanggan_list:
        c = p['koordinat_pelanggan'].split(',')
        nodes.append({
            'nama'  : p['nama_pelanggan'],
            'alamat': p['alamat_pelanggan'],
            'lat'   : float(c[0].strip()),
            'lng'   : float(c[1].strip()),
            'is_depot': False
        })

    coords = [(n['lat'], n['lng']) for n in nodes]

    # Bangun matriks & jalankan Branch & Bound
    cost_matrix = get_cost_matrix(coords)
    t0 = time.time()
    best_path, best_cost, nodes_explored, nodes_pruned, tree_depth = solve_tsp_branch_and_bound(cost_matrix)
    elapsed = round(time.time() - t0, 3)

    # Susun urutan kunjungan
    urutan = [nodes[i] for i in best_path]

    # Hitung penghematan vs rute naif (urutan 0,1,2,...,n,0)
    naive_path = list(range(len(nodes))) + [0]
    naive_cost = sum(
        haversine(coords[naive_path[i]], coords[naive_path[i+1]])
        for i in range(len(naive_path)-1)
    )
    penghematan = round((naive_cost - best_cost) / naive_cost * 100, 1) if naive_cost > 0 else 0

    # Semua koneksi (semua pasangan titik) untuk garis abu-abu
    all_connections = []
    n = len(nodes)
    for i in range(n):
        for j in range(i+1, n):
            all_connections.append({
                'from': {'lat': nodes[i]['lat'], 'lng': nodes[i]['lng']},
                'to'  : {'lat': nodes[j]['lat'], 'lng': nodes[j]['lng']},
                'dist': round(haversine(coords[i], coords[j]), 2)
            })

    # Rute optimal sebagai segmen untuk garis tebal
    optimal_segments = []
    for k in range(len(best_path)-1):
        i, j = best_path[k], best_path[k+1]
        optimal_segments.append({
            'from': {'lat': nodes[i]['lat'], 'lng': nodes[i]['lng']},
            'to'  : {'lat': nodes[j]['lat'], 'lng': nodes[j]['lng']}
        })

    # ── Tambahkan status & catatan ke setiap node urutan ──
    for node in urutan:
        node['status']  = 'belum'
        node['catatan'] = ''

    # ── Simpan ke hasil_rute (hanya tabel ini, tanpa tabel tambahan) ──
    db2 = get_db_connection()
    if db2:
        cur2 = db2.cursor()
        try:
            cur2.execute("DELETE FROM hasil_rute WHERE id_user = %s", (session['user_id'],))
            cur2.execute(
                "INSERT INTO hasil_rute (id_user, urutan_kunjungan, total_jarak, jumlah_node_eksplorasi) "
                "VALUES (%s, %s, %s, %s)",
                (session['user_id'], json.dumps(urutan, ensure_ascii=False), best_cost, nodes_explored)
            )
            db2.commit()
        except Exception as e:
            db2.rollback()
        finally:
            cur2.close()
            db2.close()

    return jsonify({
        'path'             : best_path,
        'total_jarak'      : best_cost,
        'nodes_explored'   : nodes_explored,
        'nodes_pruned'     : nodes_pruned,
        'tree_depth'       : tree_depth,
        'elapsed_sec'      : elapsed,
        'penghematan'      : penghematan,
        'urutan'           : urutan,
        'all_connections'  : all_connections,
        'optimal_segments' : optimal_segments
    })


# ─────────────────────────────────────────────
#  REKAP TUGAS
# ─────────────────────────────────────────────
@app.route('/rekap_tugas')
def rekap_tugas():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    db = get_db_connection()
    tugas_list = []
    hasil_info = None
    if db:
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_rute, urutan_kunjungan, total_jarak, waktu_optimasi, jumlah_node_eksplorasi "
            "FROM hasil_rute WHERE id_user = %s ORDER BY waktu_optimasi DESC LIMIT 1",
            (session['user_id'],)
        )
        row = cursor.fetchone()
        if row:
            hasil_info = row
            urutan_all = json.loads(row['urutan_kunjungan'])
            # Ambil hanya pelanggan (bukan depot), beri nomor urutan
            nomor = 1
            for i, node in enumerate(urutan_all):
                if not node.get('is_depot'):
                    tugas_list.append({
                        'node_index'     : i,
                        'urutan'         : nomor,
                        'nama_pelanggan' : node.get('nama', ''),
                        'alamat'         : node.get('alamat', ''),
                        'lat'            : node.get('lat', 0),
                        'lng'            : node.get('lng', 0),
                        'status'         : node.get('status', 'belum'),
                        'catatan'        : node.get('catatan', ''),
                    })
                    nomor += 1
        cursor.close()
        db.close()

    total    = len(tugas_list)
    selesai  = sum(1 for t in tugas_list if t['status'] == 'selesai')
    sedang   = sum(1 for t in tugas_list if t['status'] == 'sedang')
    progress = round(selesai / total * 100) if total > 0 else 0

    return render_template('rekap_tugas.html',
                           nama=session['nama'],
                           tugas_list=tugas_list,
                           hasil_info=hasil_info,
                           total=total,
                           selesai=selesai,
                           sedang=sedang,
                           progress=progress)

# ─────────────────────────────────────────────
#  UPDATE STATUS NODE (AJAX) — update JSON di hasil_rute
# ─────────────────────────────────────────────
@app.route('/update_status_node', methods=['POST'])
def update_status_node():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        node_index = int(request.form.get('node_index', -1))
        status     = request.form.get('status', 'belum')
        catatan    = request.form.get('catatan', '')
    except (ValueError, TypeError):
        return jsonify({'error': 'Parameter tidak valid'}), 400

    if status not in ('belum', 'sedang', 'selesai'):
        return jsonify({'error': 'Status tidak valid'}), 400

    db = get_db_connection()
    if not db:
        return jsonify({'error': 'DB connection failed'}), 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id_rute, urutan_kunjungan FROM hasil_rute "
            "WHERE id_user = %s ORDER BY waktu_optimasi DESC LIMIT 1",
            (session['user_id'],)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({'error': 'Hasil rute tidak ditemukan'}), 404

        urutan = json.loads(row['urutan_kunjungan'])
        if node_index < 0 or node_index >= len(urutan):
            return jsonify({'error': 'Index node tidak valid'}), 400

        urutan[node_index]['status']  = status
        urutan[node_index]['catatan'] = catatan

        cursor2 = db.cursor()
        cursor2.execute(
            "UPDATE hasil_rute SET urutan_kunjungan = %s WHERE id_rute = %s",
            (json.dumps(urutan, ensure_ascii=False), row['id_rute'])
        )
        db.commit()
        cursor2.close()
        return jsonify({'success': True, 'status': status})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True, port=5001)