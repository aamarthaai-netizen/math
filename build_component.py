import os
import re

os.makedirs('matheat_component', exist_ok=True)

idx = open('Index.html', 'r', encoding='utf-8', errors='ignore').read()
style = open('Style.html', 'r', encoding='utf-8', errors='ignore').read()
script = open('Script.html', 'r', encoding='utf-8', errors='ignore').read()

# remove <?!= include...
idx = re.sub(r'<\?\!= include\(\'Style\'\);\s*\?>', '', idx)
idx = re.sub(r'<\?\!= include\(\'Script\'\);\s*\?>', '', idx)

# Strip <style> tags from style if present
style = style.replace('<style>', '').replace('</style>', '')
# Strip <script> from script
script = script.replace('<script>', '').replace('</script>', '')

streamlit_polyfill = '''
<script>
    window.StreamlitArgs = {};
    let isInitialized = false;

    function sendHeight() {
        window.parent.postMessage({
            isStreamlitMessage: true,
            type: "streamlit:setFrameHeight",
            height: 900
        }, "*");
    }

    // Listen for messages from Streamlit parent
    window.addEventListener("message", function(event) {
        if (event.data.type === "streamlit:render") {
            window.StreamlitArgs = event.data.args;
            if (!isInitialized) {
                isInitialized = true;
                sendHeight();
            }
        }
    });

    // Tell Streamlit we are ready
    window.parent.postMessage({
        isStreamlitMessage: true,
        type: "streamlit:componentReady",
        apiVersion: 1
    }, "*");

    const scriptRunFunc = {
        saveHistory: function(nama, kesulitan, level, soal, kunci, jawabanPemain, status) {
            window.parent.postMessage({
                isStreamlitMessage: true,
                type: "streamlit:setComponentValue",
                value: {action: 'saveHistory', nama, kesulitan, level, soal, kunci, jawabanPemain, status}
            }, "*");
        },
        withSuccessHandler: function(callback) {
            let obj = {
                withFailureHandler: function(ferr) {
                    obj.failCb = ferr;
                    return obj;
                },
                getConfig: function() {
                    setTimeout(() => callback(window.StreamlitArgs.config || {}), 100);
                },
                getTopScores: function() {
                    setTimeout(() => callback(window.StreamlitArgs.topScores || []), 100);
                },
                getQuizData: function(tabName) {
                    setTimeout(() => {
                        let quizzes = window.StreamlitArgs.quizData || {};
                        if (quizzes[tabName]) {
                            callback(quizzes[tabName]);
                        } else {
                            if(obj.failCb) obj.failCb('No Quiz Data');
                        }
                    }, 100);
                },
                saveScore: function(nama, level, skor, nyawa, status) {
                    window.parent.postMessage({
                        isStreamlitMessage: true,
                        type: "streamlit:setComponentValue",
                        value: {action: 'saveScore', nama, level, skor, nyawa, status}
                    }, "*");
                    setTimeout(() => callback('Tersimpan'), 100);
                }
            };
            return obj;
        }
    };
    
    // Polyfill literal for google.script.run
    const google = {
        script: {
            run: scriptRunFunc
        }
    };
</script>
'''

head_insert_index = idx.find('</head>')
if head_insert_index != -1:
    idx = idx[:head_insert_index] + '\n<style>\n' + style + '\n</style>\n' + streamlit_polyfill + idx[head_insert_index:]

body_insert_index = idx.find('</body>')
if body_insert_index != -1:
    idx = idx[:body_insert_index] + '\n<script>\n' + script + '\n</script>\n' + idx[body_insert_index:]

with open('matheat_component/index.html', 'w', encoding='utf-8') as f:
    f.write(idx)

print('Successfully built matheat_component/index.html')
