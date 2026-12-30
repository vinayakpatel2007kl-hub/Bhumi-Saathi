/* Frontend logic for Bhumi Saathi. Plain JS, zero external libraries. */

(function () {
  "use strict";

  const STATUS_LABEL_HI = {
    ok: "ठीक दिखा",
    needs_check: "जाँचने लायक",
    not_checked: "जाँच नहीं की गई",
  };

  let samples = [];
  let currentVoiceText = "";

  const sampleSelect = document.getElementById("sample-select");
  const loadSampleBtn = document.getElementById("load-sample-btn");
  const sampleDescription = document.getElementById("sample-description");

  const form = document.getElementById("khatauni-form");
  const ownersList = document.getElementById("owners-list");
  const addOwnerBtn = document.getElementById("add-owner-btn");
  const resetBtn = document.getElementById("reset-btn");
  const analyzeBtn = document.getElementById("analyze-btn");
  const formError = document.getElementById("form-error");

  const resultsSection = document.getElementById("results-section");
  const overallBadge = document.getElementById("overall-badge");
  const explanationText = document.getElementById("explanation-text");
  const checklistContainer = document.getElementById("checklist-container");
  const checksSummary = document.getElementById("checks-summary");
  const resultDisclaimer = document.getElementById("result-disclaimer");
  const resultPortalLink = document.getElementById("result-portal-link");

  const voicePlayBtn = document.getElementById("voice-play-btn");
  const voiceStopBtn = document.getElementById("voice-stop-btn");
  const voiceStatus = document.getElementById("voice-status");

  function setError(message) {
    if (!message) {
      formError.hidden = true;
      formError.textContent = "";
      return;
    }
    formError.textContent = message;
    formError.hidden = false;
  }

  function setVoiceStatus(message, isWarning) {
    voiceStatus.textContent = message || "";
    voiceStatus.classList.toggle("is-warning", Boolean(isWarning));
  }

  function stopSpeech() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    voiceStopBtn.disabled = true;
    voicePlayBtn.disabled = !currentVoiceText;
  }

  function findHindiVoice() {
    if (!("speechSynthesis" in window)) {
      return null;
    }
    const voices = window.speechSynthesis.getVoices() || [];
    const exact = voices.find((v) => v.lang && v.lang.toLowerCase() === "hi-in");
    if (exact) {
      return exact;
    }
    return voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("hi")) || null;
  }

  function showNoHindiVoiceHelp() {
    setVoiceStatus(
      "आपके डिवाइस या ब्राउज़र में अभी हिंदी आवाज़ उपलब्ध नहीं है। Windows 11 में जोड़ने के लिए: " +
        "Settings > Time & language > Speech > Add voices में जाकर Hindi चुनें। " +
        "Android में: Settings > Text-to-speech output > Hindi भाषा डाउनलोड करें। " +
        "तब तक नीचे लिखा सरल हिंदी विवरण पूरा उपलब्ध है।",
      true
    );
  }

  function playSpeech() {
    if (!currentVoiceText) {
      return;
    }
    if (!("speechSynthesis" in window) || typeof window.SpeechSynthesisUtterance !== "function") {
      setVoiceStatus(
        "इस ब्राउज़र में आवाज़ में पढ़ने की सुविधा उपलब्ध नहीं है। कृपया नीचे लिखा सरल हिंदी विवरण पढ़ें।",
        true
      );
      return;
    }

    stopSpeech();
    const hindiVoice = findHindiVoice();
    if (!hindiVoice) {
      showNoHindiVoiceHelp();
      return;
    }

    const utterance = new window.SpeechSynthesisUtterance(currentVoiceText);
    utterance.lang = "hi-IN";
    utterance.voice = hindiVoice;
    utterance.rate = 0.92;

    utterance.onstart = function () {
      voiceStopBtn.disabled = false;
      setVoiceStatus("हिंदी में पढ़कर सुनाया जा रहा है। रोकने के लिए 'रोकें' बटन दबाएँ।", false);
    };
    utterance.onend = function () {
      voiceStopBtn.disabled = true;
      setVoiceStatus("पढ़ना पूरा हुआ।", false);
    };
    utterance.onerror = function () {
      voiceStopBtn.disabled = true;
      setVoiceStatus("आवाज़ चलाने में दिक्कत आई। आप नीचे लिखा सरल हिंदी विवरण पढ़ सकते हैं।", true);
    };

    window.speechSynthesis.speak(utterance);
  }

  function createOwnerRow(owner) {
    const data = owner || { name: "", share: "", is_deceased: false };
    const row = document.createElement("div");
    row.className = "owner-row";

    const nameField = document.createElement("div");
    nameField.className = "field";
    const nameLabel = document.createElement("label");
    nameLabel.textContent = "हिस्सेदार का नाम";
    const nameInput = document.createElement("input");
    nameInput.type = "text";
    nameInput.className = "owner-name";
    nameInput.placeholder = "जैसे: रामकिशन वर्मा";
    nameInput.value = data.name || "";
    nameField.appendChild(nameLabel);
    nameField.appendChild(nameInput);

    const shareField = document.createElement("div");
    shareField.className = "field";
    const shareLabel = document.createElement("label");
    shareLabel.textContent = "हिस्सा";
    const shareInput = document.createElement("input");
    shareInput.type = "text";
    shareInput.className = "owner-share";
    shareInput.placeholder = "जैसे: 1/2";
    shareInput.value = data.share || "";
    shareField.appendChild(shareLabel);
    shareField.appendChild(shareInput);

    const footer = document.createElement("div");
    footer.className = "owner-row-footer";

    const checkLabel = document.createElement("label");
    checkLabel.className = "checkbox-label";
    const deceasedCheck = document.createElement("input");
    deceasedCheck.type = "checkbox";
    deceasedCheck.className = "owner-deceased";
    deceasedCheck.checked = Boolean(data.is_deceased);
    const checkText = document.createElement("span");
    checkText.textContent = "स्वर्गीय / मृतक दर्ज है";
    checkLabel.appendChild(deceasedCheck);
    checkLabel.appendChild(checkText);

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-remove";
    removeBtn.textContent = "हटाएँ";
    removeBtn.addEventListener("click", function () {
      if (ownersList.children.length > 1) {
        row.remove();
      } else {
        nameInput.value = "";
        shareInput.value = "";
        deceasedCheck.checked = false;
      }
    });

    footer.appendChild(checkLabel);
    footer.appendChild(removeBtn);

    row.appendChild(nameField);
    row.appendChild(shareField);
    row.appendChild(footer);
    return row;
  }

  function populateForm(record) {
    document.getElementById("khata-number").value = record.khata_number || "";
    document.getElementById("gata-number").value = record.gata_number || "";
    document.getElementById("area").value = record.area || "";
    document.getElementById("area-unit").value = record.area_unit || "हेक्टेयर";
    document.getElementById("village").value = record.village || "";
    document.getElementById("tehsil").value = record.tehsil || "";
    document.getElementById("district").value = record.district || "";
    document.getElementById("id-name").value = record.id_name || "";
    document.getElementById("remarks").value = record.remarks || "";

    ownersList.innerHTML = "";
    const list = Array.isArray(record.owners) && record.owners.length > 0 ? record.owners : [{}];
    list.forEach(function (owner) {
      ownersList.appendChild(createOwnerRow(owner));
    });
    setError("");
  }

  function collectPayload() {
    const owners = [];
    ownersList.querySelectorAll(".owner-row").forEach(function (row) {
      const name = row.querySelector(".owner-name").value.trim();
      const share = row.querySelector(".owner-share").value.trim();
      const isDeceased = row.querySelector(".owner-deceased").checked;
      if (name || share || isDeceased) {
        owners.push({
          name: name,
          share: share,
          is_deceased: isDeceased,
        });
      }
    });

    return {
      khata_number: document.getElementById("khata-number").value.trim(),
      gata_number: document.getElementById("gata-number").value.trim(),
      area: document.getElementById("area").value.trim(),
      area_unit: document.getElementById("area-unit").value,
      village: document.getElementById("village").value.trim(),
      tehsil: document.getElementById("tehsil").value.trim(),
      district: document.getElementById("district").value.trim(),
      id_name: document.getElementById("id-name").value.trim(),
      remarks: document.getElementById("remarks").value.trim(),
      owners: owners,
    };
  }

  function renderResults(data) {
    stopSpeech();
    currentVoiceText = data.voice_text_hi || "";
    voicePlayBtn.disabled = !currentVoiceText;
    setVoiceStatus("", false);

    if (data.overall_status === "clean") {
      overallBadge.textContent = "कोई मुख्य जाँच बिंदु नहीं मिला";
      overallBadge.className = "status-badge badge-ok";
    } else {
      overallBadge.textContent = data.checklist.length + " जाँचने लायक बिंदु";
      overallBadge.className = "status-badge badge-needs_check";
    }

    explanationText.textContent = data.explanation_hi || "";

    checklistContainer.innerHTML = "";
    if (Array.isArray(data.checklist) && data.checklist.length > 0) {
      data.checklist.forEach(function (item) {
        const card = document.createElement("div");
        card.className = "checklist-item";

        const title = document.createElement("h4");
        title.textContent = "जाँचने लायक: " + item.title_hi;

        const guidance = document.createElement("p");
        guidance.textContent = item.guidance_hi;

        const ask = document.createElement("p");
        ask.className = "ask-line";
        ask.textContent = item.ask_hi;

        card.appendChild(title);
        card.appendChild(guidance);
        card.appendChild(ask);
        checklistContainer.appendChild(card);
      });
    } else {
      const cleanBox = document.createElement("div");
      cleanBox.className = "clean-box";
      const cleanText = document.createElement("p");
      cleanText.textContent =
        "चारों सामान्य जाँचों में कोई विशेष जाँचने लायक बिंदु नहीं मिला। अंतिम पुष्टि के लिए आधिकारिक यूपी भूलेख पोर्टल पर भी एक बार देख लें।";
      cleanBox.appendChild(cleanText);
      checklistContainer.appendChild(cleanBox);
    }

    checksSummary.innerHTML = "";
    (data.checks || []).forEach(function (check) {
      const row = document.createElement("div");
      row.className = "rule-row";

      const header = document.createElement("div");
      header.className = "rule-row-header";

      const title = document.createElement("strong");
      title.textContent = check.title_hi;

      const badge = document.createElement("span");
      badge.className = "status-badge badge-" + check.status;
      badge.textContent = STATUS_LABEL_HI[check.status] || check.status;

      const summary = document.createElement("p");
      summary.textContent = check.summary_hi;

      header.appendChild(title);
      header.appendChild(badge);
      row.appendChild(header);
      row.appendChild(summary);
      checksSummary.appendChild(row);
    });

    resultDisclaimer.textContent = data.disclaimer_hi || "";
    const portalUrl = data.official_portal_url || "https://upbhulekh.gov.in";
    resultPortalLink.href = portalUrl;
    resultPortalLink.textContent = portalUrl;

    resultsSection.hidden = false;
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function loadSamples() {
    try {
      const response = await fetch("/api/samples");
      if (!response.ok) {
        throw new Error("samples load failed");
      }
      samples = await response.json();
      sampleSelect.innerHTML = "";

      samples.forEach(function (sample) {
        const option = document.createElement("option");
        option.value = sample.id;
        option.textContent = sample.title_hi;
        sampleSelect.appendChild(option);
      });

      if (samples.length > 0) {
        sampleDescription.textContent = samples[0].description_hi;
      }
    } catch (_err) {
      sampleSelect.innerHTML = "<option value=''>नमूने लोड नहीं हो सके</option>";
      loadSampleBtn.disabled = true;
    }
  }

  sampleSelect.addEventListener("change", function () {
    const selected = samples.find(function (s) {
      return s.id === sampleSelect.value;
    });
    sampleDescription.textContent = selected ? selected.description_hi : "";
  });

  loadSampleBtn.addEventListener("click", function () {
    const selected = samples.find(function (s) {
      return s.id === sampleSelect.value;
    });
    if (!selected) {
      return;
    }
    stopSpeech();
    resultsSection.hidden = true;
    populateForm(selected.record);
  });

  addOwnerBtn.addEventListener("click", function () {
    ownersList.appendChild(createOwnerRow());
  });

  resetBtn.addEventListener("click", function () {
    stopSpeech();
    currentVoiceText = "";
    resultsSection.hidden = true;
    populateForm({
      area_unit: "हेक्टेयर",
      owners: [{ name: "", share: "", is_deceased: false }],
    });
  });

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    setError("");

    const payload = collectPayload();
    if (!payload.khata_number || !payload.gata_number || !payload.area) {
      setError("कृपया खाता संख्या, गाटा संख्या और क्षेत्रफल जरूर भरें।");
      return;
    }

    const unnamedOwner = payload.owners.some(function (owner) {
      return !owner.name;
    });
    if (unnamedOwner) {
      setError("कृपया प्रत्येक दर्ज हिस्सेदार का नाम भरें या खाली पंक्ति हटा दें।");
      return;
    }

    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "जाँच की जा रही है...";

    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        setError("विवरण की जाँच नहीं हो सकी। कृपया सभी खाने सही तरह भरकर दोबारा प्रयास करें।");
        return;
      }

      const data = await response.json();
      renderResults(data);
    } catch (_err) {
      setError("सर्वर से संपर्क नहीं हो पाया। कृपया जांचें कि ऐप चल रहा है और फिर प्रयास करें।");
    } finally {
      analyzeBtn.disabled = false;
      analyzeBtn.textContent = "सरल हिंदी में समझें और जाँचें";
    }
  });

  voicePlayBtn.addEventListener("click", playSpeech);
  voiceStopBtn.addEventListener("click", function () {
    stopSpeech();
    setVoiceStatus("आवाज़ रोक दी गई है।", false);
  });

  window.addEventListener("beforeunload", stopSpeech);

  // Initial empty owner row and sample list fetch.
  ownersList.appendChild(createOwnerRow());
  if ("speechSynthesis" in window) {
    // Trigger voice list population early so Hindi voice detection is ready on click.
    window.speechSynthesis.getVoices();
  }
  loadSamples();
})();
