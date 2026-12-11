// The home page: checks that the API answers, using the address in config.js.

const apiStatus = document.querySelector("#api-status");

async function checkApi() {
  try {
    const response = await fetch(API_BASE + "/members");
    if (!response.ok) {
      throw new Error(`${response.status} ${response.statusText}`);
    }
    const members = await response.json();
    apiStatus.textContent = `The API answers at ${API_BASE}: ${members.length} members.`;
    apiStatus.className = "";
  } catch (error) {
    apiStatus.textContent = `No answer from the API at ${API_BASE} (${error.message}).`;
    apiStatus.className = "error";
  }
}

checkApi();