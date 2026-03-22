/**
 * Whack-a-Rat - High Performance UI Version
 * Large CSS Grid, massive emoji targets, highly responsive.
 */

function initWhackARat(container, onComplete) {
    container.innerHTML = `
        <div class="game-ui" style="justify-content: space-around;">
            <div id="war-score">Score: 0</div>
            <div id="war-time">Time: 20s</div>
            <div id="war-missed">Missed: 0</div>
        </div>
        <div class="rat-grid" id="rat-grid">
            ${Array.from({length: 9}).map((_, i) => `
                <div class="rat-hole" data-idx="${i}">
                    <div class="rat-entity">🐀</div>
                </div>
            `).join('')}
        </div>
    `;

    const holes = document.querySelectorAll('.rat-hole');
    
    let score = 0;
    let missed = 0;
    let timeLeft = 20;
    let isGameOver = false;
    let logs = [];
    const sessionId = AppState.playerInfo.sessionId || 'sess_demo';
    
    let activeHole = null;
    let spawnTime = null;
    let ratTimeout = null;

    function logEvent(type, valueObj) {
        logs.push({
            session_id: sessionId,
            player_id: AppState.playerInfo.nickname || 'anon',
            timestamp_ms: Date.now(),
            difficulty: AppState.playerInfo.difficulty,
            event_type: type,
            reaction_time_ms: valueObj.rt || null,
            score_total: score,
            rats_missed_total: missed,
            event_value: JSON.stringify(valueObj)
        });
    }

    function spawnRat() {
        if (isGameOver) return;
        
        if (activeHole) {
            activeHole.classList.remove('active');
            missed++;
            document.getElementById('war-missed').innerText = `Missed: ${missed}`;
            logEvent('miss', { target: activeHole.dataset.idx });
        }

        const idx = Math.floor(Math.random() * 9);
        activeHole = holes[idx];
        activeHole.classList.add('active');
        spawnTime = Date.now();
        logEvent('spawn', { target: idx });

        // Speed based on difficulty
        const diff = AppState.playerInfo.difficulty;
        let p = 1000;
        if (diff === 'easy') p = 1500;
        if (diff === 'hard') p = 600;

        ratTimeout = setTimeout(spawnRat, p);
    }

    holes.forEach(hole => {
        // Use mousedown/touchstart for instant registration (faster than click)
        const hit = (e) => {
            e.preventDefault();
            if (isGameOver) return;
            
            if (hole === activeHole) {
                // Hit!
                const rt = Date.now() - spawnTime;
                score += 10;
                document.getElementById('war-score').innerText = `Score: ${score}`;
                logEvent('hit', { target: hole.dataset.idx, rt: rt });
                
                hole.classList.remove('active');
                activeHole = null;
                clearTimeout(ratTimeout);
                
                // Show visual feedback
                const entity = hole.querySelector('.rat-entity');
                entity.innerText = '💥';
                setTimeout(() => { entity.innerText = '🐀'; }, 300);

                setTimeout(spawnRat, 300); // Wait a bit before next spawn
            } else {
                // Wrong hole penalty
                score = Math.max(0, score - 5);
                document.getElementById('war-score').innerText = `Score: ${score}`;
                logEvent('wrong_hit', { target: hole.dataset.idx });
            }
        };

        hole.addEventListener('mousedown', hit);
        hole.addEventListener('touchstart', hit, {passive: false});
    });

    // Timer
    const timerInt = setInterval(() => {
        timeLeft--;
        document.getElementById('war-time').innerText = `Time: ${timeLeft}s`;
        if (timeLeft <= 0) {
            endGame();
        }
    }, 1000);

    function endGame() {
        isGameOver = true;
        clearInterval(timerInt);
        clearTimeout(ratTimeout);
        if (activeHole) activeHole.classList.remove('active');

        document.getElementById('rat-grid').innerHTML = `
            <div style="grid-column: 1 / -1; display:flex; align-items:center; justify-content:center;">
                <h1 style="font-size: 4rem; color: #fff;">Time Up!</h1>
            </div>
        `;
        
        logEvent('game_over', { final_score: score });
        
        setTimeout(() => {
            onComplete('whack_a_rat', score, logs);
        }, 1500);
    }

    logEvent('game_start', {});
    
    // Start first rat
    setTimeout(spawnRat, 1000);
}
