/**
 * Buzz Wire - Precision and Focus Game
 * Trace the wire without touching the edges.
 */

function initBuzzWire(container, onComplete) {
    container.innerHTML = `
        <div class="game-ui">
            <div id="bw-score">Mistakes: 0</div>
            <div id="bw-time">Time: 0s</div>
        </div>
        <canvas id="bw-canvas"></canvas>
    `;

    const canvas = document.getElementById('bw-canvas');
    const ctx = canvas.getContext('2d');
    
    // Resize to container
    canvas.width = container.clientWidth;
    canvas.height = container.clientHeight;

    // Game State
    let mistakes = 0;
    let isGameOver = false;
    let isPlaying = false;
    let logs = [];
    let startTime = Date.now();
    let timeElapsed = 0;
    const sessionId = AppState.playerInfo.sessionId || 'sess_demo';

    // The Path
    const pathWidth = 70;
    const playerRadius = 15;
    const pathNodes = [
        {x: 100, y: 100},
        {x: canvas.width - 150, y: 100},
        {x: canvas.width - 150, y: canvas.height/2},
        {x: 150, y: canvas.height/2},
        {x: 150, y: canvas.height - 100},
        {x: canvas.width - 100, y: canvas.height - 100}
    ];
    
    const startZone = {x: 100, y: 100, radius: 40};
    const endZone = {x: canvas.width - 100, y: canvas.height - 100, radius: 40};

    let player = { x: 100, y: 100 };
    let isDragging = false;
    let inPenalty = false;

    // -------- GAZE TRACKING (WebGazer) --------
    let currentGazeX = null;
    let currentGazeY = null;
    let currentGazeConf = 0.0;
    
    if (window.webgazer) {
        window.webgazer.setGazeListener(function(data) {
            if (data == null || isGameOver) return;
            const rect = canvas.getBoundingClientRect();
            currentGazeX = data.x - rect.left;
            currentGazeY = data.y - rect.top;
            currentGazeConf = 0.9;
        });
    }

    function logEvent(type, valueObj) {
        logs.push({
            session_id: sessionId,
            player_id: AppState.playerInfo.nickname || 'anon',
            timestamp_ms: Date.now(),
            gaze_x: currentGazeX !== null ? currentGazeX : player.x, 
            gaze_y: currentGazeY !== null ? currentGazeY : player.y,
            confidence: currentGazeConf || 1.0,
            difficulty: AppState.playerInfo.difficulty,
            event_type: type,
            event_value: JSON.stringify(valueObj),
            score_total: Math.max(0, 100 - mistakes * 5),
            rockets_hit_total: mistakes // using this field to store mistakes
        });
    }

    function dist2(v, w) { return (v.x - w.x)**2 + (v.y - w.y)**2; }
    function distToSegmentSquared(p, v, w) {
        const l2 = dist2(v, w);
        if (l2 == 0) return dist2(p, v);
        let t = ((p.x - v.x) * (w.x - v.x) + (p.y - v.y) * (w.y - v.y)) / l2;
        t = Math.max(0, Math.min(1, t));
        return dist2(p, { x: v.x + t * (w.x - v.x), y: v.y + t * (w.y - v.y) });
    }
    
    function checkCollision(px, py) {
        // Find minimum distance to any segment of the path
        let minDist = Infinity;
        for (let i = 0; i < pathNodes.length - 1; i++) {
            const d = Math.sqrt(distToSegmentSquared({x: px, y: py}, pathNodes[i], pathNodes[i+1]));
            if (d < minDist) minDist = d;
        }
        // If distance to center of path is greater than pathWidth/2 minus player radius, it's a collision
        return minDist > (pathWidth / 2 - playerRadius);
    }

    // Input Handling
    function handleStart(e) {
        if(isGameOver) return;
        const rect = canvas.getBoundingClientRect();
        const clientX = e.touches ? e.touches[0].clientX : e.clientX;
        const clientY = e.touches ? e.touches[0].clientY : e.clientY;
        const mx = clientX - rect.left;
        const my = clientY - rect.top;
        
        // Only start dragging if they click within the start zone or on the player
        if (Math.hypot(mx - player.x, my - player.y) < playerRadius * 2) {
            isDragging = true;
            if(!isPlaying) {
                isPlaying = true;
                startTime = Date.now();
                logEvent('start_trace', {});
            }
        }
    }

    function handleMove(e) {
        if (!isDragging || isGameOver) return;
        const rect = canvas.getBoundingClientRect();
        const clientX = e.touches ? e.touches[0].clientX : e.clientX;
        const clientY = e.touches ? e.touches[0].clientY : e.clientY;
        const mx = clientX - rect.left;
        const my = clientY - rect.top;
        
        player.x = mx;
        player.y = my;

        if (checkCollision(player.x, player.y)) {
            if (!inPenalty) {
                inPenalty = true;
                mistakes++;
                document.getElementById('bw-score').innerText = `Mistakes: ${mistakes}`;
                logEvent('mistake', { x: player.x, y: player.y });
                
                // Flash red
                canvas.style.backgroundColor = '#450a0a';
                setTimeout(() => { 
                    canvas.style.backgroundColor = '#000'; 
                    inPenalty = false;
                }, 300);
            }
        }

        // Check Win
        if (Math.hypot(player.x - endZone.x, player.y - endZone.y) < endZone.radius) {
            endGame(true);
        }
        
        if(Math.random() < 0.1) logEvent('move', {x: player.x, y: player.y});
    }

    function handleEnd() {
        isDragging = false;
    }

    container.addEventListener('mousedown', handleStart);
    container.addEventListener('mousemove', handleMove);
    window.addEventListener('mouseup', handleEnd);
    
    container.addEventListener('touchstart', (e) => { handleStart(e); e.preventDefault(); }, {passive: false});
    container.addEventListener('touchmove', (e) => { handleMove(e); e.preventDefault(); }, {passive: false});
    window.addEventListener('touchend', handleEnd);

    // Timer
    const timerInt = setInterval(() => {
        if(isPlaying && !isGameOver) {
            timeElapsed = Math.floor((Date.now() - startTime) / 1000);
            document.getElementById('bw-time').innerText = `Time: ${timeElapsed}s`;
        }
    }, 1000);

    function draw() {
        if (isGameOver) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw Path
        ctx.beginPath();
        ctx.moveTo(pathNodes[0].x, pathNodes[0].y);
        for(let i=1; i<pathNodes.length; i++) {
            ctx.lineTo(pathNodes[i].x, pathNodes[i].y);
        }
        ctx.strokeStyle = '#4f46e5'; // Primary color path
        ctx.lineWidth = pathWidth;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.stroke();
        
        // Inner path lighter
        ctx.beginPath();
        ctx.moveTo(pathNodes[0].x, pathNodes[0].y);
        for(let i=1; i<pathNodes.length; i++) {
            ctx.lineTo(pathNodes[i].x, pathNodes[i].y);
        }
        ctx.strokeStyle = '#818cf8';
        ctx.lineWidth = pathWidth - 10;
        ctx.stroke();

        // Start/End Zones
        ctx.fillStyle = '#10b981';
        ctx.beginPath();
        ctx.arc(startZone.x, startZone.y, startZone.radius, 0, Math.PI*2);
        ctx.fill();
        ctx.fillStyle = '#accent';
        
        // End flag
        ctx.font = '40px Arial';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText('🏁', endZone.x, endZone.y);

        // Player
        ctx.fillStyle = inPenalty ? '#ef4444' : '#ffd700'; // Red if mistake, else yellow
        ctx.beginPath();
        ctx.arc(player.x, player.y, playerRadius, 0, Math.PI*2);
        ctx.fill();
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 3;
        ctx.stroke();

        if(!isPlaying) {
            ctx.fillStyle = 'rgba(0,0,0,0.6)';
            ctx.fillRect(0,0,canvas.width, canvas.height);
            ctx.fillStyle = '#fff';
            ctx.fillText('Drag the dot to start', canvas.width/2, canvas.height/2);
        }

        requestAnimationFrame(draw);
    }

    function endGame(success) {
        isGameOver = true;
        clearInterval(timerInt);
        
        const finalTime = Date.now() - startTime;
        const finalScore = Math.max(0, 100 - mistakes * 5 - Math.max(0, (finalTime/1000 - 15)) * 2);
        
        ctx.fillStyle = 'rgba(0,0,0,0.8)';
        ctx.fillRect(0,0,canvas.width, canvas.height);
        ctx.fillStyle = '#10b981';
        ctx.font = '50px var(--font-heading)';
        ctx.fillText(success ? 'Circuit Complete!' : 'Time Up!', canvas.width/2, canvas.height/2);
        
        logEvent('game_over', { 
            final_score: Math.round(finalScore), 
            total_time_ms: finalTime,
            mistakes: mistakes 
        });
        
        setTimeout(() => {
            onComplete('buzz_wire', Math.round(finalScore), logs);
        }, 2000);
    }

    logEvent('game_loaded', {});
    draw();
}
