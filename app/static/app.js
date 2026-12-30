/* Frontend logic for Bhumi Saathi. Plain JS, zero external libraries. */

(function () {
  "use strict";

  const STATUS_LABEL_HI = {
    ok: "ठीक दिखा",
    needs_check: "जाँचने लायक",
    not_checked: "जाँच नहीं की गई",
  };

  const DEVANAGARI_DIGITS = {
    "०": "0",
    "१": "1",
    "२": "2",
    "३": "3",
    "४": "4",
    "५": "5",
    "६": "6",
    "७": "7",
    "८": "8",
    "९": "9",
  };

  let samples = [];
  let currentVoiceText = "";
  let ownerCounter = 0;

  const sampleSelect = document.getElementById("sample-select");
  const loadSampleBtn = document.getElementById("load-sample-btn");
  const sampleDescription = document.getElementById("sample-description");
  const sampleError = document.getElementById("sample-error");
  const sampleErrorText = document.getElementById("sample-error-text");
  const retrySamplesBtn = document.getElementById("retry-samples-btn");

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

  function normalizeDigits(text) {
    return String(text || "")
      .replace(/[०-९]/g, function (ch) {
        return DEVANAGARI_DIGITS[ch] || ch;
      })
      .trim();
  }

  function clearInvalidMarks() {
    form.querySelectorAll(".is-invalid").forEach(function (el) {
      el.classList.remove("is-invalid");
      el.removeAttribute("aria-invalid");
    });
  }

  function markInvalid(el) {
    if (!el) {
      return;
    }
    el.classList.add("is-invalid");
    el.setAttribute("aria-invalid", "true");
    el.focus();
  }

  function setError(message, invalidElement) {
    clearInvalidMarks();
    if (!message) {
      formError.hidden = true;
      formError.textContent = "";
      return;
    }
    formError.textContent = message;
    formError.hidden = false;
    if (invalidElement) {
      markInvalid(invalidElement);
    }
    formError.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function validateShareText(rawShare) {
    const cleaned = normalizeDigits(rawShare);
    if (!cleaned) {
      return { valid: true };
    }
    if (cleaned.startsWith("-")) {
      return { valid: false, reason: "negative" };
    }
    const fractionMatch = cleaned.match(/^(\d+)\s*\/\s*(\d+)$/);
    if (fractionMatch) {
      if (Number(fractionMatch[2]) === 0) {
        return { valid: false, reason: "zero_denominator" };
      }
      return { valid: true };
    }
    if (/^\d+(?:\.\d+)?$/.test(cleaned)) {
      return { valid: true };
    }
    return { valid: false, reason: "format" };
  }

  function setVoiceStatus(message, isWarning) {
    if (!message) {
      voiceStatus.textContent = "";
      voiceStatus.classList.remove("is-warning");
      voiceStatus.hidden = true;
      return;
    }
    voiceStatus.textContent = message;
    voiceStatus.classList.toggle("is-warning", Boolean(isWarning));
    voiceStatus.hidden = false;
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
    const exact = voices.find(function (v) {
      return v.lang && v.lang.toLowerCase() === "hi-in";
    });
    if (exact) {
      return exact;
    }
    return (
      voices.find(function (v) {
        return v.lang && v.lang.toLowerCase().startsWith("hi");
      }) || null
    );
  }

  function showNoHindiVoiceHelp() {
    setVoiceStatus(
      "आपके डिवाइस या ब्राउज़र में अभी हिंदी आवाज़ उपलब्ध नहीं है। Windows 11 में जोड़ने के लिए: " +
        "Settings > Time & language > Speech > Add voices में जाकर Hindi चुनें। " +
        "Android में: Settings > Text-to-speech output में Hindi भाषा डाउनलोड करें। " +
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
      setVoiceStatus("पढ़ना पूरा हुआ। दोबारा सुनने के लिए 'सुनें' बटन दबाएँ।", false);
    };
    utterance.onerror = function () {
      voiceStopBtn.disabled = true;
      setVoiceStatus(
        "आवाज़ चलाने में दिक्कत आई। आप 'सुनें' फिर दबाएँ या नीचे लिखा सरल हिंदी विवरण पढ़ें।",
        true
      );
    };

    window.speechSynthesis.speak(utterance);
  }

  function updateOwnerTitles() {
    ownersList.querySelectorAll(".owner-row").forEach(function (row, idx) {
      const titleEl = row.querySelector(".owner-row-title");
      if (titleEl) {
        titleEl.textContent = "हिस्सेदार " + (idx + 1);
      }
    });
  }

  function createOwnerRow(owner) {
    ownerCounter += 1;
    const rowId = ownerCounter;
    const data = owner || { name: "", share: "", is_deceased: false };

    const row = document.createElement("div");
    row.className = "owner-row";

    const rowTitle = document.createElement("p");
    rowTitle.className = "owner-row-title";

    const nameId = "owner-name-" + rowId;
    const shareId = "owner-share-" + rowId;
    const deceasedId = "owner-deceased-" + rowId;

    const nameField = document.createElement("div");
    nameField.className = "field";
    const nameLabel = document.createElement("label");
    nameLabel.htmlFor = nameId;
    nameLabel.textContent = "हिस्सेदार का नाम";
    const nameInput = document.createElement("input");
    nameInput.type = "text";
    nameInput.id = nameId;
    nameInput.className = "owner-name";
    nameInput.autocomplete = "off";
    nameInput.value = data.name || "";
    nameField.appendChild(nameLabel);
    nameField.appendChild(nameInput);

    const shareField = document.createElement("div");
    shareField.className = "field";
    const shareLabel = document.createElement("label");
    shareLabel.htmlFor = shareId;
    shareLabel.textContent = "हिस्सा";
    const shareInput = document.createElement("input");
    shareInput.type = "text";
    shareInput.id = shareId;
    shareInput.className = "owner-share";
    shareInput.autocomplete = "off";
    shareInput.value = data.share || "";
    shareField.appendChild(shareLabel);
    shareField.appendChild(shareInput);

    const footer = document.createElement("div");
    footer.className = "owner-row-footer";

    const checkLabel = document.createElement("label");
    checkLabel.className = "checkbox-label";
    checkLabel.htmlFor = deceasedId;
    const deceasedCheck = document.createElement("input");
    deceasedCheck.type = "checkbox";
    deceasedCheck.id = deceasedId;
    deceasedCheck.className = "owner-deceased";
    deceasedCheck.checked = Boolean(data.is_deceased);
    const checkText = document.createElement("span");
    checkText.textContent = "स्वर्गीय / मृतक दर्ज है";
    checkLabel.appendChild(deceasedCheck);
    checkLabel.appendChild(checkText);

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-remove";
    removeBtn.textContent = "इस हिस्सेदार को हटाएँ";
    removeBtn.addEventListener("click", function () {
      if (ownersList.children.length > 1) {
        row.remove();
        updateOwnerTitles();
      } else {
        nameInput.value = "";
        shareInput.value = "";
        deceasedCheck.checked = false;
        nameInput.classList.remove("is-invalid");
        shareInput.classList.remove("is-invalid");
      }
    });

    footer.appendChild(checkLabel);
    footer.appendChild(removeBtn);

    row.appendChild(rowTitle);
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
    updateOwnerTitles();
    setError("");
  }

  function collectFormState() {
    const ownerEntries = [];
    ownersList.querySelectorAll(".owner-row").forEach(function (row, idx) {
      const nameInput = row.querySelector(".owner-name");
      const shareInput = row.querySelector(".owner-share");
      const deceasedCheck = row.querySelector(".owner-deceased");
      const name = nameInput.value.trim();
      const share = shareInput.value.trim();
      const isDeceased = deceasedCheck.checked;
      if (name || share || isDeceased) {
        ownerEntries.push({
          index: idx + 1,
          name: name,
          share: share,
          is_deceased: isDeceased,
          nameInput: nameInput,
          shareInput: shareInput,
        });
      }
    });

    return {
      khataInput: document.getElementById("khata-number"),
      gataInput: document.getElementById("gata-number"),
      areaInput: document.getElementById("area"),
      ownerEntries: ownerEntries,
      payload: {
        khata_number: document.getElementById("khata-number").value.trim(),
        gata_number: document.getElementById("gata-number").value.trim(),
        area: document.getElementById("area").value.trim(),
        area_unit: document.getElementById("area-unit").value,
        village: document.getElementById("village").value.trim(),
        tehsil: document.getElementById("tehsil").value.trim(),
        district: document.getElementById("district").value.trim(),
        id_name: document.getElementById("id-name").value.trim(),
        remarks: document.getElementById("remarks").value.trim(),
        owners: ownerEntries.map(function (item) {
          return {
            name: item.name,
            share: item.share,
            is_deceased: item.is_deceased,
          };
        }),
      },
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
    sampleError.hidden = true;
    loadSampleBtn.disabled = true;
    sampleSelect.innerHTML = "<option value=''>उदाहरण चुनें</option>";
    sampleDescription.hidden = true;
    sampleDescription.textContent = "";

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
        sampleDescription.hidden = false;
        loadSampleBtn.disabled = false;
      }
    } catch (_err) {
      sampleSelect.innerHTML = "<option value=''>उदाहरण उपलब्ध नहीं</option>";
      sampleErrorText.textContent =
        "काल्पनिक नमूने अभी लोड नहीं हो सके क्योंकि सर्वर से संपर्क नहीं हो पाया। कृपया कुछ सेकंड रुककर 'फिर से कोशिश करें' दबाएँ, या नीचे के खाने में विवरण खुद भरें।";
      sampleError.hidden = false;
    }
  }

  sampleSelect.addEventListener("change", function () {
    const selected = samples.find(function (s) {
      return s.id === sampleSelect.value;
    });
    if (selected && selected.description_hi) {
      sampleDescription.textContent = selected.description_hi;
      sampleDescription.hidden = false;
    } else {
      sampleDescription.textContent = "";
      sampleDescription.hidden = true;
    }
  });

  retrySamplesBtn.addEventListener("click", loadSamples);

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
    const row = createOwnerRow();
    ownersList.appendChild(row);
    updateOwnerTitles();
    const input = row.querySelector(".owner-name");
    if (input) {
      input.focus();
    }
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

  // Remove red highlight as soon as the user starts fixing a field.
  form.addEventListener("input", function (event) {
    if (event.target && event.target.classList.contains("is-invalid")) {
      event.target.classList.remove("is-invalid");
      event.target.removeAttribute("aria-invalid");
    }
  });

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    setError("");

    const state = collectFormState();
    const payload = state.payload;

    if (!payload.khata_number) {
      setError(
        "खाता संख्या खाली है। कृपया खतौनी से देखकर खाता संख्या भरें (उदाहरण: 00124), फिर दोबारा बटन दबाएँ।",
        state.khataInput
      );
      return;
    }

    if (!payload.gata_number) {
      setError(
        "गाटा / खसरा संख्या खाली है। कृपया खतौनी में लिखा गाटा नंबर भरें (उदाहरण: 418), फिर दोबारा प्रयास करें।",
        state.gataInput
      );
      return;
    }

    if (!payload.area) {
      setError(
        "क्षेत्रफल खाली है। कृपया जमीन का क्षेत्रफल लिखें (उदाहरण: 1.2500), फिर दोबारा जाँचें।",
        state.areaInput
      );
      return;
    }

    if (!/\d|[०-९]/.test(payload.area)) {
      setError(
        "क्षेत्रफल में अंक नहीं मिले। कृपया सही संख्या लिखें (उदाहरण: 1.2500), फिर दोबारा जाँचें।",
        state.areaInput
      );
      return;
    }

    if (state.ownerEntries.length === 0) {
      const firstOwnerName = ownersList.querySelector(".owner-name");
      setError(
        "कोई हिस्सेदार दर्ज नहीं किया गया है। कृपया कम से कम एक हिस्सेदार का नाम और उसका हिस्सा लिखें, फिर दोबारा बटन दबाएँ।",
        firstOwnerName
      );
      return;
    }

    for (let i = 0; i < state.ownerEntries.length; i += 1) {
      const entry = state.ownerEntries[i];
      if (!entry.name) {
        setError(
          "हिस्सेदार " +
            entry.index +
            " का नाम खाली है। कृपया उसका नाम लिखें या 'इस हिस्सेदार को हटाएँ' बटन से वह पंक्ति हटा दें।",
          entry.nameInput
        );
        return;
      }

      const shareCheck = validateShareText(entry.share);
      if (!shareCheck.valid) {
        if (shareCheck.reason === "zero_denominator") {
          setError(
            "हिस्सेदार '" +
              entry.name +
              "' का हिस्सा '" +
              entry.share +
              "' मान्य नहीं है क्योंकि बटे के नीचे 0 नहीं हो सकता। कृपया 1/2, 1/3 या 0.25 जैसा हिस्सा लिखकर फिर जाँचें।",
            entry.shareInput
          );
        } else if (shareCheck.reason === "negative") {
          setError(
            "हिस्सेदार '" +
              entry.name +
              "' का हिस्सा माइनस में नहीं हो सकता। कृपया सही धनात्मक हिस्सा (जैसे 1/2 या 0.25) लिखकर फिर जाँचें।",
            entry.shareInput
          );
        } else {
          setError(
            "हिस्सेदार '" +
              entry.name +
              "' का हिस्सा '" +
              entry.share +
              "' पढ़ा नहीं जा सका। कृपया भिन्न (जैसे 1/2, 1/3), दशमलव (जैसे 0.25) या हिंदी अंक (जैसे १/२) में लिखकर दोबारा प्रयास करें।",
            entry.shareInput
          );
        }
        return;
      }
    }

    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "जाँच की जा रही है...";

    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (response.status === 422) {
        setError(
          "सर्वर ने विवरण स्वीकार नहीं किया क्योंकि कुछ खाने अधूरे या गलत रूप में हैं। कृपया खाता, गाटा, क्षेत्रफल और हिस्सेदारों के नाम/हिस्से जाँचकर फिर से कोशिश करें।"
        );
        return;
      }

      if (!response.ok) {
        setError(
          "सर्वर पर तकनीकी दिक्कत आने के कारण जाँच पूरी नहीं हो सकी। कृपया कुछ सेकंड रुककर दोबारा बटन दबाएँ।"
        );
        return;
      }

      const data = await response.json();
      renderResults(data);
    } catch (_err) {
      setError(
        "सर्वर से संपर्क नहीं हो पाया। यह इंटरनेट दिक्कत या Render सर्वर के जागने में लग रहे समय के कारण हो सकता है। कृपया 10-15 सेकंड रुककर 'सरल हिंदी में समझें और जाँचें' बटन फिर से दबाएँ।"
      );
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
  updateOwnerTitles();
  if ("speechSynthesis" in window) {
    // Trigger voice list population early so Hindi voice detection is ready on click.
    window.speechSynthesis.getVoices();
  }
  loadSamples();
})();
