import os, sys, pygame, random, math

# ------------------ CONFIG ------------------
LARGURA, ALTURA = 960, 540
ARQ_FUNDO     = "imagemdefundo.png"
ARQ_NAVE      = "dose_nave_player.png"
ARQ_INIMIGO   = "nave_inimiga.png"
ARQ_MISSIL    = "Missil_pequeno_png.png"

ESCALA_NAVE     = 0.15
ESCALA_INIMIGO  = 0.09
ESCALA_MISSIL   = 0.05

VEL_PIXELS_POR_SEG = 800

# Parallax (descendo)
BG1_BASE_SPEED = 160
BG2_BASE_SPEED = 260
PARALLAX_X1, PARALLAX_Y1 = 0.20, 0.35
PARALLAX_X2, PARALLAX_Y2 = 0.35, 0.55

# Zoom do fundo
BG_ZOOM = 3.3

# Tiros
MISSIL_VEL_BASE = 600         # velocidade base do tiro (px/s)
MISSIL_VEL_INC  = 300         # quanto aumenta por power-up tiro_rapido
COOLDOWN_MS     = 200         # intervalo mínimo entre disparos (ms)

# Asteroides
AST_QTD_L1 = 18
AST_QTD_L2 = 12
AST_SPEED_L1 = (90, 130)
AST_SPEED_L2 = (180, 260)
AST_SIZE_L1  = (2, 4)
AST_SIZE_L2  = (4, 7)

# Dificuldade / progressão por metas (10 -> 50 -> 150 -> 450 -> ...)
ENEMY_START_COUNT   = 1
ENEMY_MAX_COUNT     = 6
ENEMY_BASE_SPEED    = 120
ENEMY_SPEED_PER_LVL = 20
BG_SPEED_FACTOR_LVL = 1.08

# Power-ups
PU_FALL_SPEED     = 180
PU_SIZE           = (24, 24)
# Tipos disponíveis
PU_TYPES          = ("vida", "tiro_duplo", "tiro_rapido")
# Pesos (aumente 'tiro_duplo' para cair mais vezes)
PU_WEIGHTS = {
    "vida": 1,
    "tiro_duplo": 4,   # ⇦ mais probabilidade de cair
    "tiro_rapido": 1,
}
KILL_DROP_CHANCE = 0.20  # 20% de chance de cair power-up ao matar inimigo

# Vidas / dano
VIDAS_INICIAIS = 3
INVENC_MS = 1000
PISCAS_POR_SEG = 10

# Visual
LEVEL_FLASH_MS = 600
HUD_COLOR = (240, 240, 240)
FASE_CORES = [  # tintas leves por fase (cicladas)
    (255,255,255,  0),   # Fase 0: sem tinta
    (220,240,255, 40),   # Fase 1: azulado
    (240,220,255, 40),   # Fase 2: magenta
    (255,235,210, 50),   # Fase 3: âmbar
    (220,255,220, 40),   # Fase 4: esverdeado
    (255,220,220, 40),   # Fase 5: rosado
]
# --------------------------------------------

def caminho_rel(*partes):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), *partes)

def tenta_achar(*rel_path_options):
    for partes in rel_path_options:
        p = caminho_rel(*partes)
        if os.path.exists(p):
            return p
    return None

def draw_tiled(dest, img, offx, offy):
    """Cobre a tela com a imagem (zoomada), com wrap, centralizada."""
    w, h = img.get_width(), img.get_height()
    cx = (w - LARGURA) * 0.5
    cy = (h - ALTURA) * 0.5
    ox = int(offx + cx) % w
    oy = int(offy + cy) % h
    dest.blit(img, (-ox,     -oy))
    dest.blit(img, (-ox + w, -oy))
    dest.blit(img, (-ox,   -oy + h))
    dest.blit(img, (-ox + w, -oy + h))

def novo_inimigo_rect(img):
    return img.get_rect(midbottom=(random.randint(50, LARGURA-50), -10))

def cria_asteroides(qtd, size_range, speed_range):
    asts = []
    for _ in range(qtd):
        x = random.randint(0, LARGURA)
        y = random.randint(-ALTURA, ALTURA)
        r = random.randint(*size_range)
        v = random.randint(*speed_range)
        shade = random.randint(170, 240)
        asts.append({"x": float(x), "y": float(y), "r": r, "v": v, "c": (shade, shade, shade)})
    return asts

def weighted_choice(weights_dict):
    itens = list(weights_dict.items())
    total = sum(w for _, w in itens)
    r = random.uniform(0, total)
    acum = 0
    for k, w in itens:
        acum += w
        if r <= acum:
            return k
    return itens[-1][0]

def spawn_powerup():
    t = weighted_choice(PU_WEIGHTS)
    w, h = PU_SIZE
    rect = pygame.Rect(random.randint(20, LARGURA-20), -h, w, h)
    return {"type": t, "rect": rect, "vy": PU_FALL_SPEED}

def desenha_powerup(surface, pu):
    x, y, w, h = pu["rect"]
    if pu["type"] == "vida":
        cor = (80, 255, 120)
        pygame.draw.circle(surface, cor, (x + w//2, y + h//2), min(w,h)//3, width=2)
    elif pu["type"] == "tiro_duplo":
        cor = (90, 220, 255)
        pygame.draw.polygon(surface, cor, [(x+6,y+h-6),(x+w//2,y+6),(x+w-6,y+h-6)], width=2)
    else:  # tiro_rapido
        cor = (255,255,80)
        pygame.draw.line(surface, cor, (x+w//2, y+4), (x+w//2, y+h-4), width=3)
    pygame.draw.rect(surface, (20,20,20), pu["rect"], border_radius=6, width=1)

def calcula_offsets_tiro(n, passo):
    """Offsets x relativos ao centro para n projéteis (distribuição simétrica)."""
    if n <= 1:
        return [0]
    offsets = []
    if n % 2 == 1:
        max_i = (n // 2)
        for i in range(-max_i, max_i+1):
            offsets.append(i * passo)
    else:
        half = n // 2
        for i in range(-half, half):
            offsets.append((i + 0.5) * passo)
    return offsets

def novo_missil(x, y, vx, vy, w, h):
    return {"rect": pygame.Rect(int(x), int(y), w, h), "vx": float(vx), "vy": float(vy)}

def carregar_imgs():
    # Fundo base (zoomado)
    caminho_fundo = tenta_achar(("imagens", ARQ_FUNDO), (ARQ_FUNDO,))
    if not caminho_fundo:
        print("Fundo não encontrado!"); sys.exit()
    base = pygame.image.load(caminho_fundo).convert()
    zw, zh = int(LARGURA * BG_ZOOM), int(ALTURA * BG_ZOOM)
    base = pygame.transform.smoothscale(base, (zw, zh))

    # Player
    nave_img = pygame.image.load(tenta_achar(("imagens", ARQ_NAVE), (ARQ_NAVE,))).convert_alpha()
    w, h = nave_img.get_size()
    nave_img = pygame.transform.smoothscale(nave_img, (int(w*ESCALA_NAVE), int(h*ESCALA_NAVE)))

    # Inimigo
    inimigo_img = pygame.image.load(tenta_achar(("imagens", ARQ_INIMIGO), (ARQ_INIMIGO,))).convert_alpha()
    w, h = inimigo_img.get_size()
    inimigo_img = pygame.transform.smoothscale(inimigo_img, (int(w*ESCALA_INIMIGO), int(h*ESCALA_INIMIGO)))

    # Míssil
    missil_img = pygame.image.load(tenta_achar(("imagens", ARQ_MISSIL), (ARQ_MISSIL,))).convert_alpha()
    mw, mh = missil_img.get_size()
    missil_img = pygame.transform.smoothscale(missil_img, (int(mw*ESCALA_MISSIL), int(mh*ESCALA_MISSIL)))

    return base, nave_img, inimigo_img, missil_img

def fase_bg_from_base(base, fase):
    """Gera bg1/bg2 a partir do base aplicando uma 'tinta' suave por fase."""
    color, alpha = FASE_CORES[fase % len(FASE_CORES)][:3], FASE_CORES[fase % len(FASE_CORES)][3]
    bg1 = base.copy()
    if alpha > 0:
        tint = pygame.Surface(bg1.get_size(), pygame.SRCALPHA)
        tint.fill((*color, alpha))
        bg1.blit(tint, (0,0), special_flags=pygame.BLEND_RGBA_ADD)
    bg2 = base.copy()
    bg2.set_alpha(220)
    return bg1, bg2

def main():
    pygame.init()
    tela = pygame.display.set_mode((LARGURA, ALTURA))
    pygame.display.set_caption("game12")
    clock = pygame.time.Clock()
    fonte = pygame.font.SysFont(None, 28)
    fonte_big = pygame.font.SysFont(None, 56)

    # -------- função para (re)iniciar o jogo --------
    def reset_state():
        nonlocal base_bg, bg1, bg2, bg1_offx, bg1_offy, bg2_offx, bg2_offy, bg1_speed, bg2_speed
        nonlocal nave_img, nave_rect, vidas, ultimo_dano_ms
        nonlocal inimigo_img, inimigos, inimigo_speed
        nonlocal missil_img, mw, mh, misseis, ultimo_tiro_ms, shot_mult, missil_vel
        nonlocal ast_L1, ast_L2, powerups, pontos, level_flash_until, game_over
        nonlocal level, next_goal, fase_atual

        # imagens
        base_bg, nave_img, inimigo_img, missil_img = carregar_imgs()
        mw, mh = missil_img.get_size()

        # Fase inicial (0)
        fase_atual = 0
        bg1, bg2 = fase_bg_from_base(base_bg, fase_atual)

        # fundo
        bg1_offx = bg1_offy = 0.0
        bg2_offx = bg2_offy = 0.0
        bg1_speed = BG1_BASE_SPEED
        bg2_speed = BG2_BASE_SPEED

        # player
        nave_rect = nave_img.get_rect(center=(LARGURA//2, ALTURA//2))
        vidas = VIDAS_INICIAIS
        ultimo_dano_ms = -999999

        # inimigos
        inimigos = []
        inimigo_speed = ENEMY_BASE_SPEED
        for _ in range(ENEMY_START_COUNT):
            inimigos.append(novo_inimigo_rect(inimigo_img))

        # tiros
        misseis = []
        ultimo_tiro_ms = 0
        shot_mult = 1
        missil_vel = MISSIL_VEL_BASE  # vel. atual do tiro (aumenta com tiro_rapido)

        # asteroides
        ast_L1 = cria_asteroides(AST_QTD_L1, AST_SIZE_L1, AST_SPEED_L1)
        ast_L2 = cria_asteroides(AST_QTD_L2, AST_SIZE_L2, AST_SPEED_L2)

        # powerups
        powerups = []

        # progressão por metas: 10 -> 50 -> 150 -> 450 -> ...
        pontos = 0
        level = 0
        next_goal = 10
        level_flash_until = 0

        # estado
        game_over = False

        return (base_bg, bg1, bg2, bg1_offx, bg1_offy, bg2_offx, bg2_offy, bg1_speed, bg2_speed,
                nave_img, nave_rect, vidas, ultimo_dano_ms, inimigo_img, inimigos,
                inimigo_speed, missil_img, mw, mh, misseis, ultimo_tiro_ms,
                shot_mult, missil_vel, ast_L1, ast_L2, powerups,
                pontos, level_flash_until, game_over,
                level, next_goal, fase_atual)

    # ---- inicia estado ----
    (base_bg, bg1, bg2, bg1_offx, bg1_offy, bg2_offx, bg2_offy, bg1_speed, bg2_speed,
     nave_img, nave_rect, vidas, ultimo_dano_ms, inimigo_img, inimigos,
     inimigo_speed, missil_img, mw, mh, misseis, ultimo_tiro_ms,
     shot_mult, missil_vel, ast_L1, ast_L2, powerups,
     pontos, level_flash_until, game_over,
     level, next_goal, fase_atual) = reset_state()

    borda_tela = pygame.Rect(0, 0, LARGURA, ALTURA)

    rodando = True
    while rodando:
        dt = clock.tick(60) / 1000.0
        now = pygame.time.get_ticks()

        # ---------- Eventos ----------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                rodando = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    rodando = False
                elif event.key == pygame.K_r and game_over:
                    (base_bg, bg1, bg2, bg1_offx, bg1_offy, bg2_offx, bg2_offy, bg1_speed, bg2_speed,
                     nave_img, nave_rect, vidas, ultimo_dano_ms, inimigo_img, inimigos,
                     inimigo_speed, missil_img, mw, mh, misseis, ultimo_tiro_ms,
                     shot_mult, missil_vel, ast_L1, ast_L2, powerups,
                     pontos, level_flash_until, game_over,
                     level, next_goal, fase_atual) = reset_state()

        # Tela de game over
        if game_over:
            # anima ligeiro o fundo
            bg1_offy += bg1_speed * dt
            bg2_offy += bg2_speed * dt
            draw_tiled(tela, bg1, bg1_offx, bg1_offy)
            draw_tiled(tela, bg2, bg2_offx, bg2_offy)
            txt1 = fonte_big.render("GAME OVER", True, (255, 230, 230))
            txt2 = fonte.render("Pressione R para reiniciar", True, (230,230,230))
            tela.blit(txt1, (LARGURA//2 - txt1.get_width()//2, ALTURA//2 - 60))
            tela.blit(txt2, (LARGURA//2 - txt2.get_width()//2, ALTURA//2 + 10))
            pygame.display.flip()
            continue

        # ---------- Movimento da nave ----------
        keys = pygame.key.get_pressed()
        dx = dy = 0.0
        if keys[pygame.K_LEFT]  or keys[pygame.K_a]: dx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]: dx += 1
        if keys[pygame.K_UP]    or keys[pygame.K_w]: dy -= 1
        if keys[pygame.K_DOWN]  or keys[pygame.K_s]: dy += 1
        vx = vy = 0.0
        if dx or dy:
            mag = (dx*dx + dy*dy) ** 0.5
            dx /= mag; dy /= mag
            vx = dx * VEL_PIXELS_POR_SEG
            vy = dy * VEL_PIXELS_POR_SEG
            nave_rect.x += int(vx * dt)
            nave_rect.y += int(vy * dt)
            nave_rect.clamp_ip(borda_tela)

        # ---------- Disparo contínuo segurando espaço ----------
        if keys[pygame.K_SPACE] and (now - ultimo_tiro_ms >= COOLDOWN_MS):
            passo = max(8, missil_img.get_width())
            offsets = calcula_offsets_tiro(shot_mult, passo)
            spawn_y = nave_rect.top - missil_img.get_height() + 6
            for off in offsets:
                spawn_x = int(nave_rect.centerx + off - missil_img.get_width()//2)
                misseis.append(novo_missil(spawn_x, spawn_y, 0, -missil_vel, missil_img.get_width(), missil_img.get_height()))
            ultimo_tiro_ms = now

        # ---------- Parallax ----------
        bg1_offy -= bg1_speed * dt + (-vy) * PARALLAX_Y1 * dt
        bg2_offy -= bg2_speed * dt + (-vy) * PARALLAX_Y2 * dt
        bg1_offx -= (-vx) * PARALLAX_X1 * dt
        bg2_offx -= (-vx) * PARALLAX_X2 * dt

        # ---------- Inimigos descendo ----------
        for i, r in enumerate(inimigos):
            r.y += int(inimigo_speed * dt)
            if r.top > ALTURA:
                inimigos[i] = novo_inimigo_rect(inimigo_img)

        # ---------- Mísseis movendo + colisão ----------
        vivos = []
        for b in misseis:
            b["rect"].y += int(b["vy"] * dt)
            b["rect"].x += int(b["vx"] * dt)
            if b["rect"].bottom < 0 or b["rect"].top > ALTURA or b["rect"].right < 0 or b["rect"].left > LARGURA:
                continue
            hit = False
            for i, r in enumerate(inimigos):
                if b["rect"].colliderect(r):
                    pontos += 1
                    inimigos[i] = novo_inimigo_rect(inimigo_img)

                    # 20% de chance de dropar power-up ao matar
                    if random.random() < KILL_DROP_CHANCE:
                        powerups.append(spawn_powerup())

                    hit = True
                    break
            if not hit:
                vivos.append(b)
        misseis = vivos

        # ---------- Colisão inimigo x player ----------
        invencivel = (now - getattr(sys.modules[__name__], "ultimo_dano_ms", 0)) < INVENC_MS
        invencivel = (now - (ultimo_dano_ms)) < INVENC_MS
        if not invencivel:
            for i, r in enumerate(inimigos):
                if nave_rect.colliderect(r):
                    vidas -= 1
                    ultimo_dano_ms = now
                    inimigos[i] = novo_inimigo_rect(inimigo_img)
                    # perde bônus ao levar dano
                    shot_mult = 1
                    missil_vel = MISSIL_VEL_BASE
                    break

        # ---------- Game Over ----------
        if vidas <= 0:
            game_over = True

        # ---------- Progressão por metas (10 -> 50 -> 150 -> 450 -> ...) ----------
        if pontos >= next_goal:
            level += 1
            # acelera fundo e inimigos
            inimigo_speed = ENEMY_BASE_SPEED + ENEMY_SPEED_PER_LVL * level
            bg1_speed *= BG_SPEED_FACTOR_LVL
            bg2_speed *= BG_SPEED_FACTOR_LVL
            # +1 inimigo (até limite)
            if len(inimigos) < ENEMY_MAX_COUNT:
                inimigos.append(novo_inimigo_rect(inimigo_img))
            # dropa 2 power-ups ao subir de fase
            for _ in range(2):
                powerups.append(spawn_powerup())
            # muda de FASE (tinta do fundo) + flash
            fase_atual = level
            bg1, bg2 = fase_bg_from_base(base_bg, fase_atual)
            level_flash_until = now + LEVEL_FLASH_MS
            # próxima meta: 10 -> 50 -> depois triplica sempre
            if level == 1:
                next_goal = 50
            else:
                next_goal *= 3

        # ---------- Power-ups caindo / pegando ----------
        vivos_pu = []
        for pu in powerups:
            pu["rect"].y += int(PU_FALL_SPEED * dt)
            if pu["rect"].top > ALTURA:
                continue
            if nave_rect.colliderect(pu["rect"]):
                if pu["type"] == "vida":
                    vidas += 1
                elif pu["type"] == "tiro_duplo":
                    # empilha: duplo, triplo, ...
                    shot_mult += 1
                else:  # tiro_rapido
                    missil_vel += MISSIL_VEL_INC
                continue
            vivos_pu.append(pu)
        powerups = vivos_pu

        # ---------- Asteroides ----------
        for a in ast_L1:
            a["y"] += a["v"] * dt
            if a["y"] - a["r"] > ALTURA:
                a["x"] = random.randint(0, LARGURA)
                a["y"] = random.randint(-ALTURA, -10)
        for a in ast_L2:
            a["y"] += a["v"] * dt
            if a["y"] - a["r"] > ALTURA:
                a["x"] = random.randint(0, LARGURA)
                a["y"] = random.randint(-ALTURA, -10)

        # ---------- DESENHO ----------
        draw_tiled(tela, bg1, bg1_offx, bg1_offy)
        draw_tiled(tela, bg2, bg2_offx, bg2_offy)

        for a in ast_L1:
            pygame.draw.circle(tela, a["c"], (int(a["x"]), int(a["y"])), a["r"])
        for a in ast_L2:
            pygame.draw.circle(tela, a["c"], (int(a["x"]), int(a["y"])), a["r"])

        # player (pisca se invencível)
        if not ((now - ultimo_dano_ms) < INVENC_MS and int(now * PISCAS_POR_SEG / 1000) % 2 == 1):
            tela.blit(nave_img, nave_rect.topleft)

        # inimigos
        for r in inimigos:
            tela.blit(inimigo_img, r.topleft)

        # mísseis
        for b in misseis:
            tela.blit(missil_img, (b["rect"].x, b["rect"].y))

        # power-ups
        for pu in powerups:
            desenha_powerup(tela, pu)

        # HUD
        y = 10
        tela.blit(fonte.render(f"Pontos: {pontos}", True, HUD_COLOR), (10, y)); y += 24
        tela.blit(fonte.render(f"Vidas: {vidas}",  True, HUD_COLOR), (10, y)); y += 24
        if shot_mult > 1:
            tela.blit(fonte.render(f"Tiros x{shot_mult}", True, (120,230,255)), (10, y)); y += 24
        tela.blit(fonte.render(f"Vel. tiro: {missil_vel}px/s", True, (255,255,120)), (10, y)); y += 24
        tela.blit(fonte.render(f"Fase: {level}", True, (255,220,180)), (10, y)); y += 24
        tela.blit(fonte.render(f"Próx meta: {next_goal}", True, HUD_COLOR), (10, y)); y += 24

        # Banner/flash de fase
        if now < level_flash_until:
            alpha = int(180 * (level_flash_until - now) / LEVEL_FLASH_MS)
            overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
            overlay.fill((255, 250, 180, max(0, min(180, alpha))))
            tela.blit(overlay, (0, 0))
            txt = fonte_big.render(f"FASE {level}", True, (40, 40, 20))
            tela.blit(txt, (LARGURA//2 - txt.get_width()//2, 40))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
