/**
 * Space Ranger - High Performance Canvas Version
 * Smooth 60fps, perfect centered collisions, particle explosions.
 */

function initSpaceRanger(container, onComplete) {
    container.innerHTML = `
        <div class="game-ui">
            <div id="sr-score">Score: 0 | Missed: 0</div>
            <div id="sr-time">Time: 30s</div>
        </div>
        <canvas id="sr-canvas"></canvas>
    `;

    const canvas = document.getElementById('sr-canvas');
    const ctx = canvas.getContext('2d');
    
    // Resize to container
    canvas.width = container.clientWidth;
    canvas.height = container.clientHeight;

    // Game State
    let score = 0;
    let missed = 0;
    let timeLeft = 30;
    let isGameOver = false;
    let logs = [];
    const sessionId = AppState.playerInfo.sessionId || 'sess_demo';
    const startTime = Date.now();

    const player = { x: canvas.width / 2, y: canvas.height - 50, size: 50 };
    const enemies = [];
    const bullets = [];
    const particles = [];
    
    // Starfield Background
    const stars = [];
    for(let i=0; i<150; i++) {
        stars.push({
            x: Math.random() * canvas.width,
            y: Math.random() * canvas.height,
            size: Math.random() * 2,
            speed: Math.random() * 3 + 0.5
        });
    }

    // Controls
    let mouseX = canvas.width / 2;
    container.addEventListener('mousemove', (e) => {
        const rect = canvas.getBoundingClientRect();
        mouseX = e.clientX - rect.left;
        logEvent('move', { x: mouseX });
    });

    // Touch support
    container.addEventListener('touchmove', (e) => {
        const rect = canvas.getBoundingClientRect();
        mouseX = e.touches[0].clientX - rect.left;
        e.preventDefault();
    }, {passive: false});

    const fire = () => {
        if(isGameOver) return;
        bullets.push({ x: player.x, y: player.y - 20, speed: 10 });
        logEvent('fire', { x: player.x, y: player.y });
    };

    container.addEventListener('mousedown', fire);
    container.addEventListener('touchstart', (e) => { fire(); e.preventDefault(); }, {passive: false});
    window.addEventListener('keydown', (e) => {
        if(e.code === 'Space') { fire(); e.preventDefault(); }
    });

    // -------- GAZE TRACKING (WebGazer) --------
    let currentGazeX = null;
    let currentGazeY = null;
    let currentGazeConf = 0.0;
    
    // Initialize WebGazer if not already running
    if (window.webgazer) {
        window.webgazer.setGazeListener(function(data, elapsedTime) {
            if (data == null || isGameOver) {
                return;
            }
            // Map screen coordinates relative to the canvas
            const rect = canvas.getBoundingClientRect();
            currentGazeX = data.x - rect.left;
            currentGazeY = data.y - rect.top;
            currentGazeConf = 0.9; // Webgazer doesn't give direct confidence easily, assume high if data exists
        }).begin();
        
        // Hide the default video preview to keep the game immersive
        window.webgazer.showVideoPreview(false)
                       .showPredictionPoints(false);
    }
    // --------------------------------

    // Logging helper
    function logEvent(type, valueObj) {
        logs.push({
            session_id: sessionId,
            player_id: AppState.playerInfo.nickname || 'anon',
            timestamp_ms: Date.now(),
            gaze_x: currentGazeX !== null ? currentGazeX : mouseX, 
            gaze_y: currentGazeY !== null ? currentGazeY : player.y,
            confidence: currentGazeConf || 1.0,
            difficulty: AppState.playerInfo.difficulty,
            event_type: type,
            event_value: JSON.stringify(valueObj),
            score_total: score,
            rockets_hit_total: missed
        });
    }

    // Spawner
    setInterval(() => {
        if (isGameOver) return;
        // 80% alien, 20% rocket
        const isRocket = Math.random() < 0.2;
        enemies.push({
            x: Math.random() * (canvas.width - 60) + 30,
            y: -50,
            speed: Math.random() * 2 + 2,
            type: isRocket ? 'rocket' : 'alien',
            size: 40
        });
        logEvent('spawn', { type: isRocket ? 'rocket' : 'alien' });
    }, 800);

    // Timer
    const timerInt = setInterval(() => {
        timeLeft--;
        document.getElementById('sr-time').innerText = `Time: ${timeLeft}s`;
        if (timeLeft <= 0) {
            endGame();
        }
    }, 1000);

    function createExplosion(x, y, color) {
        for(let i=0; i<15; i++) {
            particles.push({
                x: x, y: y,
                vx: (Math.random() - 0.5) * 8,
                vy: (Math.random() - 0.5) * 8,
                life: 1.0,
                color: color
            });
        }
    }

    // Engine loop
    function update() {
        if (isGameOver) return;

        // Player Move
        player.x += (mouseX - player.x) * 0.2; // Smooth damping
        
        // Update Stars
        for (let s of stars) {
            s.y += s.speed;
            if (s.y > canvas.height) {
                s.y = 0;
                s.x = Math.random() * canvas.width;
            }
        }

        // Update Bullets
        for (let i = bullets.length - 1; i >= 0; i--) {
            bullets[i].y -= bullets[i].speed;
            if (bullets[i].y < -10) bullets.splice(i, 1);
        }

        // Update Enemies
        for (let i = enemies.length - 1; i >= 0; i--) {
            let e = enemies[i];
            e.y += e.speed;

            // Collision check with bullets
            for (let j = bullets.length - 1; j >= 0; j--) {
                let b = bullets[j];
                let dist = Math.hypot(e.x - b.x, e.y - b.y);
                if (dist < e.size) {
                    // Hit!
                    if (e.type === 'alien') {
                        score += 10;
                        createExplosion(e.x, e.y, '#10b981'); // Green explode
                        logEvent('hit_alien', { x: e.x, y: e.y });
                    } else {
                        score -= 5;
                        missed++;
                        createExplosion(e.x, e.y, '#ef4444'); // Red explode
                        logEvent('hit_rocket', { x: e.x, y: e.y });
                    }
                    document.getElementById('sr-score').innerText = `Score: ${score} | Mistakes: ${missed}`;
                    enemies.splice(i, 1);
                    bullets.splice(j, 1);
                    break;
                }
            }

            // Exited screen
            if (enemies[i] && enemies[i].y > canvas.height + 50) {
                logEvent('pass', { type: enemies[i].type });
                enemies.splice(i, 1);
            }
        }

        // Update Particles
        for (let i = particles.length - 1; i >= 0; i--) {
            particles[i].x += particles[i].vx;
            particles[i].y += particles[i].vy;
            particles[i].life -= 0.05;
            if (particles[i].life <= 0) particles.splice(i, 1);
        }
    }

    function draw() {
        if (isGameOver) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw Starfield Background
        ctx.fillStyle = '#fff';
        for (let s of stars) {
            ctx.globalAlpha = s.size / 2;
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.size, 0, Math.PI*2);
            ctx.fill();
        }
        ctx.globalAlpha = 1.0;

        // Draw Player Ship (Emoji text approach for simplicity, but huge and centered)
        ctx.font = '50px Arial';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText('🛸', player.x, player.y);

        // Draw Bullets
        ctx.fillStyle = '#ef4444';
        for (let b of bullets) {
            ctx.shadowBlur = 10;
            ctx.shadowColor = '#ff0000';
            ctx.fillRect(b.x - 3, b.y - 15, 6, 30);
            ctx.shadowBlur = 0;
        }

        // Draw Enemies
        for (let e of enemies) {
            ctx.font = '40px Arial';
            ctx.fillText(e.type === 'alien' ? '👾' : '🚀', e.x, e.y);
        }

        // Draw Particles
        for (let p of particles) {
            ctx.fillStyle = p.color;
            ctx.globalAlpha = p.life;
            ctx.beginPath();
            ctx.arc(p.x, p.y, 4, 0, Math.PI*2);
            ctx.fill();
        }
        ctx.globalAlpha = 1.0;

        requestAnimationFrame(update);
        requestAnimationFrame(draw);
    }

    function endGame() {
        isGameOver = true;
        clearInterval(timerInt);
        if (window.webgazer) {
            window.webgazer.pause(); // Pause camera to save battery
        }
        
        ctx.fillStyle = 'rgba(0,0,0,0.7)';
        ctx.fillRect(0,0,canvas.width, canvas.height);
        ctx.fillStyle = '#fff';
        ctx.font = '50px var(--font-heading)';
        ctx.fillText('Time Up!', canvas.width/2, canvas.height/2);
        
        logEvent('game_over', { final_score: score });
        
        setTimeout(() => {
            onComplete('space_ranger', score, logs);
        }, 1500);
    }

    logEvent('game_start', {});
    update();
    draw();
}
